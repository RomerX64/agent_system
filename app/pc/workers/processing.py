import logging
from core.agents.registry import AgentRegistry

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
        
        # Here we would send the response back via Outbound channel (WhatsApp/Twilio)
        # await send_outbound_message(sender, response)
        
        return response

    except Exception as e:
        logger.error(f"Error processing message: {e}", exc_info=True)
        raise
