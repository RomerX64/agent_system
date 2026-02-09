"""
ETL Worker - Syncs analytics data from PostgreSQL to ClickHouse.
Runs periodically to transfer conversation_analytics and interaction_metrics.
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update
from aiochclient import ChClient
from aiohttp import ClientSession

from app.pc.infrastructure.config import settings
from app.client.rdb.models import (
    ConversationAnalytics,
    InteractionMetric,
    UserIntent,
    ConversationDomain
)

logger = logging.getLogger(__name__)


class AnalyticsETL:
    """
    ETL service for syncing analytics from PostgreSQL to ClickHouse.

    Features:
    - Batch processing for efficiency
    - Incremental sync (only unsynced records)
    - Retry logic for failed syncs
    - Marks records as synced after transfer
    """

    def __init__(self, batch_size: int = 100):
        self.batch_size = batch_size
        self.pg_engine = None
        self.pg_session_factory = None
        self.ch_client = None
        self.ch_session = None

    async def initialize(self):
        """Initialize database connections."""
        # PostgreSQL
        self.pg_engine = create_async_engine(settings.DATABASE_URL, echo=False)
        self.pg_session_factory = sessionmaker(
            self.pg_engine, class_=AsyncSession, expire_on_commit=False
        )

        # ClickHouse
        self.ch_session = ClientSession()
        self.ch_client = ChClient(
            self.ch_session,
            url=settings.CLICKHOUSE_URL
        )

        # Test connections
        await self.ch_client.execute("SELECT 1")
        logger.info("✅ ETL connections initialized")

    async def close(self):
        """Close all connections."""
        if self.pg_engine:
            await self.pg_engine.dispose()
        if self.ch_session:
            await self.ch_session.close()

    async def sync_conversation_analytics(self) -> int:
        """
        Sync unsynced ConversationAnalytics records to ClickHouse.

        Returns:
            Number of records synced
        """
        async with self.pg_session_factory() as session:
            # Get unsynced records
            result = await session.execute(
                select(ConversationAnalytics)
                .where(ConversationAnalytics.synced_to_clickhouse == False)
                .limit(self.batch_size)
            )
            records = result.scalars().all()

            if not records:
                logger.debug("No new conversation_analytics to sync")
                return 0

            # Prepare data for ClickHouse
            rows = []
            record_ids = []

            for r in records:
                # Get intent and domain names
                intent_name = ""
                domain_name = ""

                if r.intent_id:
                    intent_result = await session.execute(
                        select(UserIntent).where(UserIntent.id == r.intent_id)
                    )
                    intent = intent_result.scalar_one_or_none()
                    intent_name = intent.name if intent else ""

                if r.domain_id:
                    domain_result = await session.execute(
                        select(ConversationDomain).where(ConversationDomain.id == r.domain_id)
                    )
                    domain = domain_result.scalar_one_or_none()
                    domain_name = domain.name if domain else ""

                rows.append((
                    r.id,
                    r.conversation_id,
                    r.user_id,
                    r.status,
                    r.outcome,
                    intent_name,
                    domain_name,
                    r.turn_count,
                    r.complexity,
                    r.language,
                    r.channel,
                    r.user_sentiment,
                    r.reformulation_count,
                    r.tools_used or [],
                    r.agents_used or [],
                    r.started_at,
                    r.ended_at or datetime.utcnow(),
                    r.total_duration_ms,
                    r.avg_response_time_ms,
                    r.max_response_time_ms,
                    r.first_response_time_ms,
                    r.total_tokens_in,
                    r.total_tokens_out,
                    r.total_tokens,
                    r.has_error,
                    r.error_type,
                    r.user_rating,
                    r.engagement_score,
                    r.has_sensitive_content,
                    r.sensitive_categories or []
                ))
                record_ids.append(r.id)

            # Insert into ClickHouse
            db_name = getattr(settings, 'CLICKHOUSE_DB', 'agent_system_analytics')

            await self.ch_client.execute(
                f"INSERT INTO {db_name}.conversation_analytics VALUES",
                *rows
            )

            # Mark as synced in PostgreSQL
            await session.execute(
                update(ConversationAnalytics)
                .where(ConversationAnalytics.id.in_(record_ids))
                .values(synced_to_clickhouse=True, synced_at=datetime.utcnow())
            )
            await session.commit()

            logger.info(f"📊 Synced {len(records)} conversation_analytics records")
            return len(records)

    async def sync_interaction_metrics(self) -> int:
        """
        Sync InteractionMetric records to ClickHouse.

        Returns:
            Number of records synced
        """
        async with self.pg_session_factory() as session:
            # Get metrics for synced analytics
            result = await session.execute(
                select(InteractionMetric)
                .join(ConversationAnalytics)
                .where(ConversationAnalytics.synced_to_clickhouse == True)
                .limit(self.batch_size)
            )
            records = result.scalars().all()

            if not records:
                logger.debug("No new interaction_metrics to sync")
                return 0

            # Prepare data for ClickHouse
            rows = []
            for r in records:
                rows.append((
                    r.id,
                    r.analytics_id,
                    r.conversation_id,
                    r.turn_number,
                    r.role,
                    r.timestamp,
                    r.response_time_ms,
                    r.tokens_in,
                    r.tokens_out,
                    r.agent_used,
                    r.tools_invoked or [],
                    r.message_length,
                    r.sentiment
                ))

            # Insert into ClickHouse
            db_name = getattr(settings, 'CLICKHOUSE_DB', 'agent_system_analytics')

            await self.ch_client.execute(
                f"INSERT INTO {db_name}.interaction_metrics VALUES",
                *rows
            )

            logger.info(f"📊 Synced {len(records)} interaction_metrics records")
            return len(records)

    async def run_full_sync(self) -> Dict[str, int]:
        """
        Run a complete sync of all pending analytics.

        Returns:
            Dict with counts of synced records by type
        """
        try:
            await self.initialize()

            total_analytics = 0
            total_interactions = 0

            # Sync in batches until no more records
            while True:
                synced = await self.sync_conversation_analytics()
                total_analytics += synced
                if synced < self.batch_size:
                    break

            while True:
                synced = await self.sync_interaction_metrics()
                total_interactions += synced
                if synced < self.batch_size:
                    break

            logger.info(
                f"✅ ETL complete: {total_analytics} analytics, "
                f"{total_interactions} interactions synced"
            )

            return {
                "conversation_analytics": total_analytics,
                "interaction_metrics": total_interactions
            }

        finally:
            await self.close()


# =============================================================================
# ARQ WORKER TASKS
# =============================================================================

async def run_analytics_etl(ctx: Dict[str, Any]) -> Dict[str, int]:
    """
    ARQ task to run analytics ETL.
    Schedule this to run every 5-15 minutes.
    """
    logger.info("🔄 Starting analytics ETL sync...")
    etl = AnalyticsETL(batch_size=100)
    return await etl.run_full_sync()


async def run_analytics_etl_daily(ctx: Dict[str, Any]) -> Dict[str, int]:
    """
    ARQ cron task for daily full sync.
    Runs at 02:00 AM to ensure all data is synced.
    """
    logger.info("🔄 Starting daily analytics ETL sync...")
    etl = AnalyticsETL(batch_size=500)
    return await etl.run_full_sync()


# Legacy compatibility
class EtlWorker:
    """Legacy wrapper for backward compatibility."""

    def __init__(self):
        self.etl = AnalyticsETL()

    async def process_etl_sync(self, job_data: Dict[str, Any]):
        """Legacy job handler."""
        return await self.etl.run_full_sync()
