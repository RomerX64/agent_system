"""
Message Processor - Core processor that routes messages through LangGraph.
Uses the Supervisor pattern for multi-agent orchestration.
"""
from typing import Any, Dict, Optional
import logging
from langchain_core.messages import HumanMessage, AIMessage

from core.engine.graph import get_graph
from core.engine.checkpoint.postgres import PostgresSaver
from core.events import EventManager
from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings

logger = logging.getLogger(__name__)


class MessageProcessor:
    """
    Core processor for handling user messages via the Agent Graph.

    This is the main entry point for processing messages through the
    LangGraph workflow with supervisor-based orchestration.

    Features:
    - Supervisor decides which agent to call
    - State persisted in PostgreSQL via checkpointer
    - Streaming support for real-time updates
    - Context enrichment from caller
    """

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        """
        Initialize the processor.

        Args:
            db_manager: Optional database manager. If None, creates from settings.
        """
        self.db_manager = db_manager
        self.graph = None
        self._initialized = False

    async def initialize(self):
        """
        Async initialization of graph and resources.
        Must be called before processing messages.
        """
        if self._initialized:
            return

        try:
            # Initialize database manager if not provided
            if self.db_manager is None:
                database_url = getattr(settings, 'DATABASE_URL', None)
                if database_url:
                    self.db_manager = DatabaseManager(database_url)

            # Create PostgreSQL checkpointer for state persistence
            checkpointer = None
            if self.db_manager:
                checkpointer = PostgresSaver(
                    session_factory=self.db_manager.session_factory,
                    table_name="graph_checkpoints"
                )

            # Build the graph with checkpointer
            self.graph = await get_graph(checkpointer=checkpointer)
            self._initialized = True
            logger.info("✅ MessageProcessor initialized with LangGraph")

        except Exception as e:
            logger.error(f"Failed to initialize MessageProcessor: {e}")
            # Allow graceful degradation - graph might work without checkpointer
            self.graph = await get_graph(checkpointer=None)
            self._initialized = True
            logger.warning("⚠️ MessageProcessor initialized without checkpointer")

    async def process(
        self,
        conversation_id: str,
        message: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Process a message through the LangGraph workflow.

        The supervisor will decide which agent to call based on the message
        and conversation context.

        Args:
            conversation_id: Unique identifier for the conversation thread.
                           Used for state persistence and history.
            message: The user's input message.
            context: Optional context dict with:
                    - user_id: User identifier
                    - channel: Channel type (whatsapp, telegram, web)
                    - chat_history: Previous messages
                    - metadata: Additional data

        Returns:
            Dict with:
                - response: The final agent response
                - agent: Which agent handled the request
                - conversation_id: The thread ID used
        """
        if not self.graph:
            await self.initialize()

        context = context or {}

        # Graph configuration - thread_id enables state persistence
        config = {
            "configurable": {
                "thread_id": conversation_id
            }
        }

        # Prepare input state matching GraphState
        input_state = {
            "messages": [HumanMessage(content=message)],
            "next": "",
            "user_id": context.get("user_id") or context.get("sender_id"),
            "conversation_id": conversation_id,
            "channel": context.get("channel_type") or context.get("channel"),
            "context": {
                k: v for k, v in context.items()
                if k not in ("user_id", "sender_id", "channel", "channel_type")
            }
        }

        response_content = ""
        agent_used = "unknown"

        try:
            # Stream through the graph
            async for event in self.graph.astream(input_state, config, stream_mode="values"):
                # Track which agent was used
                if "next" in event and event["next"] and event["next"] != "FINISH":
                    agent_used = event["next"]

                # Capture the final response
                if "messages" in event:
                    last_msg = event["messages"][-1]
                    if isinstance(last_msg, AIMessage):
                        response_content = last_msg.content
                        logger.debug(f"Agent response: {response_content[:100]}...")

            logger.info(f"✅ Processed message via {agent_used} for conversation {conversation_id}")

            return {
                "status": "success",
                "response": response_content,
                "agent": agent_used,
                "conversation_id": conversation_id
            }

        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "response": "Lo siento, hubo un error procesando tu mensaje. Por favor intenta de nuevo.",
                "agent": agent_used,
                "conversation_id": conversation_id
            }

    async def close(self):
        """Close database connections."""
        if self.db_manager:
            await self.db_manager.close()


# Singleton instance
_processor: Optional[MessageProcessor] = None


async def get_processor() -> MessageProcessor:
    """Get or create the global MessageProcessor instance."""
    global _processor
    if _processor is None:
        _processor = MessageProcessor()
        await _processor.initialize()
    return _processor
