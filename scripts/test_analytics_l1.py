
import asyncio
import logging
from arq import create_pool
from arq.connections import RedisSettings
from app.pc.infrastructure.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def trigger_test_event():
    """
    Simulates a CONVERSATION_ENDED event by directly enqueuing the L1 job in Arq.
    (Since we don't have the EventBus listener hooked up to Arq yet, we test the job directly)
    """
    logger.info("Connecting to Redis/Arq...")
    redis_settings = RedisSettings(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD
    )
    
    redis = await create_pool(redis_settings)
    
    conversation_id = "test_conv_123"
    duration = 125.5
    conversation_log = """
    User: Hola, quiero reservar una mesa para dos personas mañana a las 8pm.
    Agent: Claro, tengo disponibilidad. ¿A nombre de quién?
    User: Juan Perez.
    Agent: Perfecto Juan, tu reserva está confirmada.
    """
    
    logger.info(f"Enqueuing run_analytics_l1 job for {conversation_id}...")
    
    await redis.enqueue_job(
        "run_analytics_l1",
        conversation_id=conversation_id,
        duration=duration,
        conversation_log=conversation_log
    )
    
    logger.info("Job enqueued successfully! Check the worker logs.")
    await redis.close()

if __name__ == "__main__":
    asyncio.run(trigger_test_event())
