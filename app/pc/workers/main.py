import logging
import os
from arq.connections import RedisSettings
from arq.cron import cron
from app.pc.infrastructure.config import settings
from app.pc.workers.analytics import (
    run_analytics_l1, 
    run_analytics_l2, 
    run_analytics_l3, 
    run_analytics_l3_daily
)
from app.pc.workers.processing import process_message
from core.events import EventManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize global EventManager
from core import events
events.event_manager = EventManager(settings.REDIS_URL)

async def startup(ctx):
    logger.info("Arq Worker Starting...")
    logger.info(f"EventManager initialized with Redis: {settings.REDIS_URL}")
    # Initialize DB connections or other resources here
    # ctx["db"] = await DatabaseManager().connect()

async def shutdown(ctx):
    logger.info("Arq Worker Shutting down...")
    # Close EventManager connection
    await events.event_manager.close()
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
    
    # Cron jobs for scheduled tasks
    cron_jobs = [
        cron(run_analytics_l3_daily, hour=3, minute=0, run_at_startup=False)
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
