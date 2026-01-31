import logging
import os
from arq.connections import RedisSettings
from app.pc.infrastructure.config import settings
from app.pc.workers.analytics import run_analytics_l1, run_analytics_l2, run_analytics_l3
from app.pc.workers.processing import process_message

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def startup(ctx):
    logger.info("Arq Worker Starting...")
    # Initialize DB connections or other resources here
    # ctx["db"] = await DatabaseManager().connect()

async def shutdown(ctx):
    logger.info("Arq Worker Shutting down...")
    # await ctx["db"].close()

class WorkerSettings:
    """
    Arq Worker Configuration.
    Run with: arq app.pc.workers.main.WorkerSettings
    """
    redis_settings = RedisSettings(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD
    )
    
    # List of jobs to process
    functions = [
        run_analytics_l1,
        run_analytics_l2,
        run_analytics_l3,
        process_message,
    ]
    
    on_startup = startup
    on_shutdown = shutdown
    
    # Retry settings
    max_tries = 3
    job_timeout = 60  # seconds

if __name__ == "__main__":
    # For local development debugging
    import asyncio
    from arq import run_worker
    asyncio.run(run_worker(WorkerSettings))
