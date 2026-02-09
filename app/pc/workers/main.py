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

# Phase 3 ETL imports
from core.engine.etl_pipeline import run_daily_etl_job
from app.pc.services.archival.s3_archiver import run_monthly_archival_job
from app.pc.services.retention.retention_manager import run_retention_enforcement_job
from app.pc.workers.stream_processor import start_stream_processor, stop_stream_processor

# New flow imports
from app.pc.workers.calendar_sync import sync_reservation_calendar, resync_pending_calendars
from app.pc.workers.product_vectorizer import vectorize_product
from app.pc.workers.embedding_worker import process_embedding_job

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

    # Phase 3: Start stream processor
    if settings.get("ENABLE_STREAM_PROCESSOR", "true").lower() == "true":
        logger.info("🚀 Starting stream processor...")
        await start_stream_processor(ctx)

async def shutdown(ctx):
    logger.info("Arq Worker Shutting down...")

    # Phase 3: Stop stream processor
    if settings.get("ENABLE_STREAM_PROCESSOR", "true").lower() == "true":
        logger.info("🛑 Stopping stream processor...")
        await stop_stream_processor(ctx)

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
        # Phase 3 ETL functions
        run_daily_etl_job,
        run_monthly_archival_job,
        run_retention_enforcement_job,
        # New flows
        sync_reservation_calendar,
        vectorize_product,
        process_embedding_job,
    ]

    # Cron jobs for scheduled tasks
    cron_jobs = [
        # Analytics L3 - Daily at 3 AM
        cron(run_analytics_l3_daily, hour=3, minute=0, run_at_startup=False),
        # Phase 3 ETL - Daily at configured hour (default 3 AM)
        cron(
            run_daily_etl_job,
            hour=int(settings.get("ETL_SCHEDULE_HOUR", 3)),
            minute=0,
            run_at_startup=False
        ),
        # Phase 3 Archival - Monthly on 1st at 2 AM
        cron(run_monthly_archival_job, day=1, hour=2, minute=0, run_at_startup=False),
        # Phase 3 Retention - Daily at 6 AM
        cron(run_retention_enforcement_job, hour=6, minute=0, run_at_startup=False),
        # Calendar resync - Every 15 minutes
        cron(resync_pending_calendars, minute={0, 15, 30, 45}, run_at_startup=False),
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
