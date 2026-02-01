import logging
import time
import json
from core.agents.registry import AgentRegistry
from core.events import EventTypes, event_manager

# Ensure client agents are loaded so they are in the registry
import app.client.graph 

logger = logging.getLogger(__name__)

async def process_message(ctx, payload: dict):
    """
    Worker task to process an incoming message using the registered agents.
    """
    message_id = payload.get("message_id")
    content = payload.get("content")
    sender = payload.get("sender_id")
    start_time = time.time()

    logger.info(f"Processing message {message_id} from {sender}")

    # For this reference implementation, we pick the "restaurant_agent" directly.
    # In a real multi-agent router scenario, we might use a RouterAgent or "Supervisor" here.
    agent = AgentRegistry.get("restaurant_agent")
    
    if not agent:
        logger.error("Restaurant Agent not found in registry!")
        return "Agent not found"

    try:
        # Context can be enriched here (e.g., retrieving previous history from DB)
        context = {
            "sender_id": sender,
            "message_id": message_id,
            "chat_history": [] # TODO: Load from memory
        }
        
        response = await agent.process_message(content, context)
        
        logger.info(f"Agent Response for {sender}: {response}")
        
        # Calculate conversation metrics
        duration = time.time() - start_time
        
        # Determine success based on response (simple heuristic)
        success = response is not None and len(str(response)) > 0 and "error" not in str(response).lower()
        
        # Build conversation log
        conversation_log = json.dumps({
            "messages": [
                {"role": "user", "content": content},
                {"role": "assistant", "content": str(response)}
            ],
            "agent": "restaurant_agent",
            "context": context
        })
        
        # Emit conversation.ended event for analytics
        try:
            await event_manager.publish(
                channel="analytics",
                event_type=EventTypes.CONVERSATION_ENDED,
                data={
                    "user_id": sender,
                    "conversation_id": message_id,
                    "duration": duration,
                    "conversation_log": conversation_log,
                    "success": success,
                    "message_id": message_id,
                    "message_count": 2  # user + assistant
                }
            )
            logger.info(f"✅ Emitted conversation.ended event for {message_id}")
        except Exception as event_error:
            logger.error(f"Failed to emit conversation.ended event: {event_error}")
        
        # Here we would send the response back via Outbound channel (WhatsApp/Twilio)
        # await send_outbound_message(sender, response)
        
        return response

    except Exception as e:
        logger.error(f"Error processing message: {e}", exc_info=True)
        
        # Emit failed conversation event
        duration = time.time() - start_time
        try:
            await event_manager.publish(
                channel="analytics",
                event_type=EventTypes.CONVERSATION_ENDED,
                data={
                    "user_id": sender,
                    "conversation_id": message_id,
                    "duration": duration,
                    "conversation_log": json.dumps({
                        "messages": [{"role": "user", "content": content}],
                        "error": str(e)
                    }),
                    "success": False,
                    "message_id": message_id,
                    "message_count": 1
                }
            )
        except Exception as event_error:
            logger.error(f"Failed to emit failure event: {event_error}")
        
        raise
