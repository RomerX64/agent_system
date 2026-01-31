from typing import Any, Dict
import logging
from langchain_core.messages import HumanMessage

from core.engine.graph import get_graph
from core.events import EventManager
from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings

logger = logging.getLogger(__name__)

class MessageProcessor:
    """
    Core processor for handling user messages via the Agent Graph.
    """
    
    def __init__(self):
        # Initialize resources
        self.db_manager = DatabaseManager(settings.DATABASE_URL)
        # Event manager placeholder - pending Redis implementation in app config
        # self.event_manager = EventManager(settings.REDIS_URL)
        self.graph = None
        
    async def initialize(self):
        """Async initialization of graph and resources."""
        # Pass the session factory to the graph/checkpointer
        self.graph = await get_graph(checkpointer=self.db_manager.session_factory)
        
    async def process(self, conversation_id: str, message: str, context: Dict[str, Any] = None) -> str:
        """
        Process a message through the LangGraph workflow.
        """
        if not self.graph:
            await self.initialize()
            
        config = {"configurable": {"thread_id": conversation_id}}
        
        # Prepare input state
        # TODO: Hydrate with context if needed (e.g. recent summary)
        input_state = {
            "messages": [HumanMessage(content=message)]
        }
        
        response_content = ""
        
        async for event in self.graph.astream(input_state, config, stream_mode="values"):
            # Stream handling (can emit events to Redis here)
            if "messages" in event:
                last_msg = event["messages"][-1]
                # Log or emit "thinking" events
                logger.info(f"Graph step: {last_msg}")
                if last_msg.type == "ai":
                    response_content = last_msg.content
                    
        return response_content

    async def close(self):
        await self.db_manager.close()
