"""
Processing Worker - Handles incoming messages via ARQ queue.
Routes messages through LangGraph with supervisor-based orchestration.
Captures detailed analytics via ConversationAnalyzer.
"""
import logging
import time
import json
from datetime import datetime
from typing import Optional, Dict, Any

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from core.events import EventTypes, event_manager
from core.processing.processor import get_processor
from app.pc.services.context.memory_loader import MemoryLoader
from app.pc.services.analytics.conversation_analyzer import ConversationAnalyzer
from app.pc.infrastructure.config import settings

# Ensure client agents are loaded so they are in the registry
import app.client.graph

logger = logging.getLogger(__name__)

# Initialize singletons
memory_loader = MemoryLoader()
_db_engine = None
_async_session_factory = None


async def get_db_session() -> AsyncSession:
    """Get async database session for analytics."""
    global _db_engine, _async_session_factory

    if _db_engine is None:
        _db_engine = create_async_engine(settings.DATABASE_URL, echo=False)
        _async_session_factory = sessionmaker(
            _db_engine, class_=AsyncSession, expire_on_commit=False
        )

    return _async_session_factory()


async def process_message(ctx, payload: dict) -> Dict[str, Any]:
    """
    Worker task to process an incoming message using LangGraph.

    This worker:
    1. Extracts message data from payload
    2. Initializes ConversationAnalyzer for metrics capture
    3. Loads conversation history via MemoryLoader
    4. Routes through LangGraph Supervisor to select appropriate agent
    5. Captures timing, tokens, and quality metrics
    6. Persists analytics to PostgreSQL for ETL to ClickHouse
    7. Returns structured response

    Args:
        ctx: ARQ context containing redis connection
        payload: Message payload from ingress (IncomingMessage schema)

    Returns:
        Dict with status, response, agent used, duration, and metrics
    """
    # Extract fields from IncomingMessage schema
    message_id = payload.get("message_id")
    content = payload.get("text_body") or payload.get("content", "")
    sender = payload.get("sender_id")
    channel_type = payload.get("channel_type", "unknown")
    content_type = payload.get("content_type", "text")
    media_url = payload.get("media_url")

    # If audio content, transcribe first
    if content_type == "audio" and media_url and not content:
        try:
            from app.pc.services.providers.stt_provider import transcribe_from_url
            logger.info(f"🎤 Transcribing audio from {sender}...")
            content = await transcribe_from_url(media_url)
            logger.info(f"🎤 Transcription: {content[:100]}...")
        except Exception as stt_err:
            logger.error(f"STT failed for {message_id}: {stt_err}")
            content = "[Audio message — transcription failed]"

    # Get or determine conversation_id
    conversation_id = payload.get("metadata", {}).get("conversation_id") or message_id

    logger.info(f"📥 Processing message {message_id} from {sender} via {channel_type}")

    # Initialize ConversationAnalyzer for metrics tracking
    analyzer = ConversationAnalyzer(
        conversation_id=conversation_id,
        user_id=sender,
        channel=channel_type
    )
    analyzer.start()

    # Track user message turn
    analyzer.start_turn(role="user", message=content)
    analyzer.end_turn()  # User message doesn't have response time

    try:
        # Load conversation history from memory
        chat_history = await memory_loader.load_context(conversation_id)

        # Build context for the processor
        context = {
            "sender_id": sender,
            "user_id": sender,
            "message_id": message_id,
            "conversation_id": conversation_id,
            "channel_type": channel_type,
            "chat_history": chat_history,
            "metadata": payload.get("metadata", {})
        }

        # Start assistant turn timer
        analyzer.start_turn(role="assistant", message="")

        # Get the processor and route through LangGraph
        processor = await get_processor()
        result = await processor.process(
            conversation_id=conversation_id,
            message=content,
            context=context
        )

        # Get response details
        response = result.get("response", "")
        agent_used = result.get("agent", "unknown")

        # End assistant turn with metrics
        # TODO: Get actual token counts from LLM response
        tokens_in = len(content.split()) * 2  # Rough estimate
        tokens_out = len(response.split()) * 2  # Rough estimate

        analyzer.end_turn(
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            agent_used=agent_used,
            tools_invoked=result.get("tools_used", [])
        )

        logger.info(f"✅ Agent '{agent_used}' response for {sender}: {response[:100]}...")

        # Determine success and outcome
        success = result.get("status") == "success" and len(response) > 0
        outcome = "resolved" if success else "unresolved"
        status = "completed" if success else "incomplete"

        # Save analytics to database
        try:
            async with await get_db_session() as session:
                analytics = await analyzer.finalize(
                    session=session,
                    status=status,
                    outcome=outcome,
                    has_error=not success,
                    error_type=result.get("error_type") if not success else None
                )
                logger.debug(f"📊 Saved analytics ID: {analytics.id}")
        except Exception as analytics_error:
            logger.warning(f"Failed to save analytics: {analytics_error}")

        # Build conversation log for L1/L2 analytics
        conversation_log = json.dumps({
            "messages": [
                {"role": "user", "content": content},
                {"role": "assistant", "content": response}
            ],
            "agent": agent_used,
            "conversation_id": conversation_id
        }, default=str)

        # Emit conversation.ended event for async analytics
        try:
            await event_manager.publish(
                channel="analytics",
                event_type=EventTypes.CONVERSATION_ENDED,
                data={
                    "user_id": sender,
                    "conversation_id": conversation_id,
                    "duration": analyzer.response_times[-1] if analyzer.response_times else 0,
                    "conversation_log": conversation_log,
                    "success": success,
                    "message_id": message_id,
                    "message_count": analyzer.turn_count,
                    "agent": agent_used,
                    "channel": channel_type,
                    "total_tokens": analyzer.total_tokens_in + analyzer.total_tokens_out,
                    "complexity": analyzer.calculate_complexity(),
                    "engagement_score": analyzer.calculate_engagement_score()
                }
            )
            logger.debug(f"📊 Emitted conversation.ended event for {message_id}")
        except Exception as event_error:
            logger.warning(f"Failed to emit analytics event: {event_error}")

        # Save message to history for future context
        try:
            await memory_loader.save_message(
                conversation_id=conversation_id,
                role="user",
                content=content,
                message_id=message_id
            )
            await memory_loader.save_message(
                conversation_id=conversation_id,
                role="assistant",
                content=response
            )
        except Exception as save_error:
            logger.warning(f"Failed to save messages to history: {save_error}")

        # Return response with metrics
        return {
            "status": "success",
            "message_id": message_id,
            "response": response,
            "agent": agent_used,
            "conversation_id": conversation_id,
            "metrics": {
                "duration_ms": analyzer.response_times[-1] if analyzer.response_times else 0,
                "turn_count": analyzer.turn_count,
                "tokens_in": analyzer.total_tokens_in,
                "tokens_out": analyzer.total_tokens_out,
                "complexity": analyzer.calculate_complexity(),
                "engagement_score": analyzer.calculate_engagement_score()
            }
        }

    except Exception as e:
        logger.error(f"❌ Error processing message: {e}", exc_info=True)

        # End turn with error
        analyzer.end_turn()

        # Save failed analytics
        try:
            async with await get_db_session() as session:
                await analyzer.finalize(
                    session=session,
                    status="incomplete",
                    outcome="unresolved",
                    has_error=True,
                    error_type="technical"
                )
        except Exception as analytics_error:
            logger.error(f"Failed to save error analytics: {analytics_error}")

        # Emit failed conversation event
        try:
            await event_manager.publish(
                channel="analytics",
                event_type=EventTypes.CONVERSATION_ENDED,
                data={
                    "user_id": sender,
                    "conversation_id": conversation_id,
                    "duration": analyzer.response_times[-1] if analyzer.response_times else 0,
                    "conversation_log": json.dumps({
                        "messages": [{"role": "user", "content": content}],
                        "error": str(e)
                    }),
                    "success": False,
                    "message_id": message_id,
                    "message_count": analyzer.turn_count,
                    "agent": "unknown",
                    "channel": channel_type
                }
            )
        except Exception as event_error:
            logger.error(f"Failed to emit failure event: {event_error}")

        raise
