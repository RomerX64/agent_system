import logging
import json
from typing import Dict, Any
from datetime import datetime, timedelta
from app.pc.services.analytics_service import AnalyticsService
from app.pc.infrastructure.analytics import AnalyticsService as ClickHouseService
from app.pc.infrastructure.config import settings
from core.events import EventTypes, event_manager
import redis.asyncio as redis

logger = logging.getLogger(__name__)

analytics_service = AnalyticsService()
clickhouse_service = ClickHouseService(settings.CLICKHOUSE_URL)


async def on_conversation_ended(message: Dict[str, Any]):
    """
    Event subscriber for conversation.ended events.
    Automatically triggers L1 analytics.
    """
    try:
        data = message.get("data", {})
        conversation_id = data.get("conversation_id")
        user_id = data.get("user_id")
        duration = data.get("duration")
        conversation_log = data.get("conversation_log")
        success = data.get("success")
        message_count = data.get("message_count", 0)
        
        logger.info(f"📊 Received conversation.ended event for {conversation_id}")
        
        # Trigger L1 analysis (this will be done via ARQ in production)
        # For now, we'll call directly to establish the pattern
        await run_analytics_l1(
            ctx={},  # ARQ context not needed for direct call
            conversation_id=conversation_id,
            user_id=user_id,
            duration=duration,
            conversation_log=conversation_log,
            success=success,
            message_count=message_count
        )
        
    except Exception as e:
        logger.error(f"Error in on_conversation_ended: {e}", exc_info=True)


async def run_analytics_l1(ctx: Dict[str, Any], conversation_id: str, user_id: str, 
                           duration: float, conversation_log: str, success: bool,
                           message_count: int) -> None:
    """
    Arq Job: Execute L1 Analysis.
    Triggered by: CONVERSATION_ENDED event.
    """
    logger.info(f"🔍 Starting L1 Analytics for {conversation_id}")
    
    try:
        # Run L1 analysis
        result = await analytics_service.analyze_l1(user_id, duration, conversation_log)
        
        # Save to ClickHouse analytics_basic
        await clickhouse_service.connect()
        await clickhouse_service.execute(
            f"""
            INSERT INTO {settings.CLICKHOUSE_DB}.analytics_basic 
            (conversation_id, user_id, sentiment, success, duration, message_count, 
             confidence_score, key_issues, timestamp)
            VALUES
            """,
            params={
                "conversation_id": conversation_id,
                "user_id": user_id,
                "sentiment": result.get("sentiment", "neutral"),
                "success": success,
                "duration": duration,
                "message_count": message_count,
                "confidence_score": result.get("confidence", 0.0),
                "key_issues": result.get("issues", []),
                "timestamp": datetime.utcnow()
            }
        )
        
        logger.info(f"✅ L1 Result saved: sentiment={result.get('sentiment')}, success={success}")
        
        # Check if L2 analysis is needed
        requires_deep = (
            not success or 
            result.get("sentiment") == "negative" or
            result.get("confidence", 1.0) < 0.7
        )
        
        if requires_deep:
            logger.info("⚠️ Triggering L2 Deep Analysis...")
            # In production, enqueue via ARQ
            # await ctx["redis"].enqueue_job("run_analytics_l2", ...)
            # For now, call directly
            await run_analytics_l2(ctx, conversation_log, conversation_id, user_id)
        
    except Exception as e:
        logger.error(f"❌ L1 Analytics Error: {e}", exc_info=True)
        raise


async def run_analytics_l2(ctx: Dict[str, Any], conversation_log: str, 
                           conversation_id: str, user_id: str) -> None:
    """
    Arq Job: Execute L2 Deep Analysis.
    Triggered by: L1 when issues detected.
    """
    logger.info(f"🔬 Starting L2 Deep Analysis for {conversation_id}")
    
    try:
        result = await analytics_service.analyze_l2(conversation_log)
        
        # Save to ClickHouse analytics_deep
        await clickhouse_service.connect()
        await clickhouse_service.execute(
            f"""
            INSERT INTO {settings.CLICKHOUSE_DB}.analytics_deep 
            (conversation_id, user_id, quality_score, coherence_score, 
             completeness_score, relevance_score, issues, recommendations, 
             agent_performance, conversation_summary, timestamp)
            VALUES
            """,
            params={
                "conversation_id": conversation_id,
                "user_id": user_id,
                "quality_score": result.get("quality_score", 0.0),
                "coherence_score": result.get("coherence", 0.0),
                "completeness_score": result.get("completeness", 0.0),
                "relevance_score": result.get("relevance", 0.0),
                "issues": result.get("issues", []),
                "recommendations": result.get("recommendations", []),
                "agent_performance": json.dumps(result.get("performance", {})),
                "conversation_summary": result.get("summary", ""),
                "timestamp": datetime.utcnow()
            }
        )
        
        logger.info(f"✅ L2 Deep Analysis completed: quality={result.get('quality_score')}")
        
    except Exception as e:
        logger.error(f"❌ L2 Analytics Error: {e}", exc_info=True)
        raise


async def run_analytics_l3_daily(ctx: Dict[str, Any]) -> None:
    """
    Arq Cron Job: Daily L3 Pattern Analysis.
    Scheduled: Daily at 03:00 AM
    """
    logger.info("📈 Starting L3 Daily Pattern Analysis...")
    
    try:
        await clickhouse_service.connect()
        
        # Get yesterday's date range
        yesterday = datetime.utcnow().date() - timedelta(days=1)
        period = yesterday.strftime("%Y-%m-%d")
        
        # Query aggregated data from ClickHouse
        query = f"""
        SELECT
            count() as total_conversations,
            avg(duration) as avg_duration,
            sum(success) as success_count,
            groupArray(sentiment) as sentiments,
            groupArray(key_issues) as all_issues
        FROM {settings.CLICKHOUSE_DB}.analytics_basic
        WHERE toDate(timestamp) = '{yesterday}'
        """
        
        rows = await clickhouse_service.fetch(query)
        
        if not rows:
            logger.warning(f"No data found for {period}")
            return
        
        row = rows[0]
        aggregated_data = json.dumps({
            "total_conversations": row[0],
            "avg_duration": row[1],
            "success_count": row[2],
            "success_rate": row[2] / row[0] if row[0] > 0 else 0,
            "sentiments": row[3],
            "issues": row[4]
        })
        
        # Run L3 analysis
        result = await analytics_service.detect_patterns(period, aggregated_data)
        
        # Save to analytics_patterns
        await clickhouse_service.execute(
            f"""
            INSERT INTO {settings.CLICKHOUSE_DB}.analytics_patterns 
            (period, period_start, period_end, total_conversations, success_rate,
             avg_duration, common_issues, trends, recommendations, timestamp)
            VALUES
            """,
            params={
                "period": "daily",
                "period_start": datetime.combine(yesterday, datetime.min.time()),
                "period_end": datetime.combine(yesterday, datetime.max.time()),
                "total_conversations": row[0],
                "success_rate": row[2] / row[0] if row[0] > 0 else 0,
                "avg_duration": row[1],
                "common_issues": json.dumps(result.get("common_issues", [])),
                "trends": json.dumps(result.get("trends", [])),
                "recommendations": json.dumps(result.get("recommendations", [])),
                "timestamp": datetime.utcnow()
            }
        )
        
        logger.info(f"✅ L3 Daily Analysis completed for {period}")
        logger.info(f"   Success Rate: {row[2]/row[0]*100:.1f}%")
        logger.info(f"   Avg Duration: {row[1]:.2f}s")
        
    except Exception as e:
        logger.error(f"❌ L3 Analytics Error: {e}", exc_info=True)
        raise
    finally:
        await clickhouse_service.close()


# Legacy function name for compatibility
async def run_analytics_l3(ctx: Dict[str, Any], period: str, aggregated_data: str) -> None:
    """Legacy wrapper for L3 analysis."""
    await run_analytics_l3_daily(ctx)
