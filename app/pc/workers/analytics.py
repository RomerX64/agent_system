import logging
from typing import Dict, Any
from app.pc.services.analytics_service import AnalyticsService
from core.events import EventTypes, event_manager # Suggesting we might need to emit events

logger = logging.getLogger(__name__)

analytics_service = AnalyticsService()

async def run_analytics_l1(ctx: Dict[str, Any], conversation_id: str, duration: float, conversation_log: str) -> None:
    """
    Arq Job: Execute L1 Analysis.
    Triggered by: CONVERSATION_ENDED event.
    """
    logger.info(f"Starting L1 Analytics for {conversation_id}")
    try:
        result = await analytics_service.analyze_l1(conversation_id, duration, conversation_log)
        
        # Save result to DB (Placeholder until DB Manager is fully linked in worker ctx)
        # await db.save_l1(result)
        logger.info(f"L1 Result for {conversation_id}: {result}")
        
        if result.get("requires_deep_analysis", False):
            logger.info("Triggering L2 Analysis...")
            # Enqueue L2 job
            await ctx["redis"].enqueue_job("run_analytics_l2", conversation_log=conversation_log, conversation_id=conversation_id)
            
    except Exception as e:
        logger.error(f"L1 Analytics Error: {e}")
        # Arq will retry based on settings
        raise

async def run_analytics_l2(ctx: Dict[str, Any], conversation_log: str, conversation_id: str) -> None:
    """
    Arq Job: Execute L2 Analysis.
    Triggered by: L1 'requires_deep_analysis'.
    """
    logger.info(f"Starting L2 Analytics for {conversation_id}")
    try:
        result = await analytics_service.analyze_l2(conversation_log)
        
        # Save result to DB
        # await db.save_l2(result)
        logger.info(f"L2 Result for {conversation_id}: {result}")
        
    except Exception as e:
        logger.error(f"L2 Analytics Error: {e}")
        raise

async def run_analytics_l3(ctx: Dict[str, Any], period: str, aggregated_data: str) -> None:
    """
    Arq Job: Critical Pattern Analysis (L3).
    Triggered by: Cron / Scheduled.
    """
    logger.info(f"Starting L3 Analytics for period {period}")
    try:
        result = await analytics_service.detect_patterns(period, aggregated_data)
        
        # Save result
        logger.info(f"L3 Patterns: {result}")
        
    except Exception as e:
        logger.error(f"L3 Analytics Error: {e}")
        raise
