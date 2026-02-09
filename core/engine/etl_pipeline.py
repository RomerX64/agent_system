"""
ETL Pipeline for data migration from PostgreSQL to ClickHouse.

This module handles:
1. Daily batch migration of data older than retention window
2. Row count verification
3. Soft delete in PostgreSQL with delayed hard purge
4. Automated scheduling via ARQ worker

Tables migrated:
- messages
- conversations
- events  
- conversation_summaries

Data Flow:
PostgreSQL (hot, 30 days) → ClickHouse (cold, 365 days) → MinIO (archive, 7 years)
"""

import asyncio
import logging
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from sqlalchemy import text, select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from aiochclient import ChClient
from aiohttp import ClientSession

# Import infrastructure
from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ETLMetrics:
    """Metrics for ETL job monitoring."""
    table_name: str
    rows_extracted: int = 0
    rows_loaded: int = 0
    rows_verified: int = 0
    rows_soft_deleted: int = 0
    duration_seconds: float = 0.0
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class ETLPipeline:
    """
    ETL Pipeline for migrating PostgreSQL data to ClickHouse.
    
    Configuration via environment variables:
    - RETENTION_DAYS_POSTGRES: Days to keep in hot storage (default: 30)
    - ETL_BATCH_SIZE: Records per batch (default: 10000)
    - CLICKHOUSE_HOST: ClickHouse server host
    - CLICKHOUSE_PORT: ClickHouse HTTP port
    """
    
    def __init__(
        self,
        db_manager: DatabaseManager,
        clickhouse_host: str,
        clickhouse_port: int,
        clickhouse_database: str = "default"
    ):
        self.db_manager = db_manager
        self.clickhouse_host = clickhouse_host
        self.clickhouse_port = clickhouse_port
        self.clickhouse_database = clickhouse_database
        
        # Configuration
        self.retention_days = int(settings.get("RETENTION_DAYS_POSTGRES", 30))
        self.batch_size = int(settings.get("ETL_BATCH_SIZE", 10000))
        self.purge_delay_days = int(settings.get("PURGE_DELAY_DAYS", 60))
        
        # Tables to migrate
        self.tables = settings.get("ETL_TABLES", "messages,conversations,events,conversation_summaries").split(",")
        
    async def run_daily_etl(self) -> Dict[str, ETLMetrics]:
        """
        Run daily ETL job for all tables.
        
        Returns:
            Dict mapping table names to their ETL metrics
        """
        logger.info("🚀 Starting daily ETL pipeline")
        start_time = datetime.now()
        
        results = {}
        cutoff_date = datetime.now() - timedelta(days=self.retention_days)
        
        logger.info(f"📅 Migrating data older than {cutoff_date.isoformat()}")
        
        for table in self.tables:
            try:
                metrics = await self._migrate_table(table.strip(), cutoff_date)
                results[table] = metrics
                
                logger.info(
                    f"✅ {table}: Migrated {metrics.rows_loaded} rows in {metrics.duration_seconds:.2f}s"
                )
                
            except Exception as e:
                logger.error(f"❌ Failed to migrate {table}: {e}", exc_info=True)
                results[table] = ETLMetrics(
                    table_name=table,
                    errors=[str(e)]
                )
        
        # Run verification
        verification_passed = await self._verify_migration(cutoff_date)
        
        if not verification_passed:
            logger.error("❌ Verification failed - NOT performing cleanup")
            return results
        
        logger.info("✅ Verification passed - proceeding with soft delete")
        
        # Soft delete in PostgreSQL
        await self._soft_delete_migrated_data(cutoff_date)
        
        # Hard delete old archived data
        await self._purge_old_archived_data()
        
        total_duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"✅ Daily ETL completed in {total_duration:.2f}s")
        
        return results
    
    async def _migrate_table(
        self,
        table_name: str,
        cutoff_date: datetime
    ) -> ETLMetrics:
        """
        Migrate a single table from PostgreSQL to ClickHouse.
        
        Args:
            table_name: Name of the table to migrate
            cutoff_date: Only migrate rows older than this date
            
        Returns:
            ETLMetrics with migration statistics
        """
        start_time = datetime.now()
        metrics = ETLMetrics(table_name=table_name)
        
        logger.info(f"📦 Migrating table: {table_name}")
        
        try:
            # Extract from PostgreSQL
            rows = await self._extract_from_postgres(table_name, cutoff_date)
            metrics.rows_extracted = len(rows)
            
            if not rows:
                logger.info(f"ℹ️  No data to migrate for {table_name}")
                return metrics
            
            # Transform to ClickHouse format
            transformed = self._transform_rows(table_name, rows)
            
            # Load to ClickHouse in batches
            async with ClientSession() as session:
                client = ChClient(
                    session,
                    url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
                )
                
                target_table = f"{self.clickhouse_database}.{table_name}_log"
                
                for i in range(0, len(transformed), self.batch_size):
                    batch = transformed[i:i + self.batch_size]
                    
                    await client.execute(
                        f"INSERT INTO {target_table} VALUES",
                        *batch
                    )
                    
                    metrics.rows_loaded += len(batch)
                    logger.debug(f"  Loaded batch: {metrics.rows_loaded}/{metrics.rows_extracted}")
                    
                    # Avoid overwhelming ClickHouse
                    await asyncio.sleep(0.1)
            
            metrics.duration_seconds = (datetime.now() - start_time).total_seconds()
            
        except Exception as e:
            logger.error(f"❌ Error migrating {table_name}: {e}", exc_info=True)
            metrics.errors.append(str(e))
            raise
        
        return metrics
    
    async def _extract_from_postgres(
        self,
        table_name: str,
        cutoff_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Extract rows from PostgreSQL table.
        
        Args:
            table_name: Table to extract from
            cutoff_date: Only extract rows older than this
            
        Returns:
            List of row dictionaries
        """
        # Determine the timestamp column based on table
        timestamp_column = self._get_timestamp_column(table_name)
        
        query = text(f"""
            SELECT * FROM {table_name}
            WHERE {timestamp_column} < :cutoff_date
            AND (archived IS NULL OR archived = FALSE)
            ORDER BY {timestamp_column}
        """)
        
        async with self.db_manager.session_factory() as session:
            result = await session.execute(query, {"cutoff_date": cutoff_date})
            rows = result.mappings().all()
            
        logger.info(f"  Extracted {len(rows)} rows from {table_name}")
        return [dict(row) for row in rows]
    
    def _transform_rows(
        self,
        table_name: str,
        rows: List[Dict[str, Any]]
    ) -> List[tuple]:
        """
        Transform PostgreSQL rows to ClickHouse format.
        
        Args:
            table_name: Source table name
            rows: Rows to transform
            
        Returns:
            List of tuples ready for ClickHouse insertion
        """
        if table_name == "messages":
            return self._transform_messages(rows)
        elif table_name == "conversations":
            return self._transform_conversations(rows)
        elif table_name == "events":
            return self._transform_events(rows)
        elif table_name == "conversation_summaries":
            return self._transform_summaries(rows)
        else:
            raise ValueError(f"Unknown table: {table_name}")
    
    def _transform_messages(self, rows: List[Dict]) -> List[tuple]:
        """Transform messages table rows."""
        return [
            (
                str(row["id"]),
                str(row.get("conversation_id", "")),
                row.get("role", "user"),
                row.get("content", ""),
                row.get("created_at", datetime.now()),
                row.get("updated_at", datetime.now()),
                json.dumps(row.get("metadata", {})),
            )
            for row in rows
        ]
    
    def _transform_conversations(self, rows: List[Dict]) -> List[tuple]:
        """Transform conversations table rows."""
        return [
            (
                str(row["id"]),
                str(row.get("user_id", "")),
                row.get("channel", "unknown"),
                row.get("status", "active"),
                row.get("started_at", datetime.now()),
                row.get("ended_at"),
                json.dumps(row.get("metadata", {})),
            )
            for row in rows
        ]
    
    def _transform_events(self, rows: List[Dict]) -> List[tuple]:
        """Transform events table rows."""
        return [
            (
                str(row["id"]),
                row.get("event_type", "unknown"),
                str(row.get("conversation_id")) if row.get("conversation_id") else None,
                str(row.get("user_id")) if row.get("user_id") else None,
                json.dumps(row.get("payload", {})),
                row.get("created_at", datetime.now()),
            )
            for row in rows
        ]
    
    def _transform_summaries(self, rows: List[Dict]) -> List[tuple]:
        """Transform conversation_summaries table rows."""
        return [
            (
                str(row["id"]),
                str(row.get("conversation_id", "")),
                row.get("summary_text", ""),
                row.get("summary_style", "conversational"),
                row.get("token_count", 0),
                row.get("coherence_score"),
                row.get("created_at", datetime.now()),
            )
            for row in rows
        ]
    
    async def _verify_migration(self, cutoff_date: datetime) -> bool:
        """
        Verify that row counts match between PostgreSQL and ClickHouse.
        
        Args:
            cutoff_date: Date cutoff for verification
            
        Returns:
            True if verification passed, False otherwise
        """
        logger.info("🔍 Verifying migration...")
        
        verification_passed = True
        
        for table_name in self.tables:
            try:
                # Count in PostgreSQL (non-archived rows older than cutoff)
                timestamp_column = self._get_timestamp_column(table_name.strip())
                
                pg_query = text(f"""
                    SELECT COUNT(*) FROM {table_name}
                    WHERE {timestamp_column} < :cutoff_date
                    AND (archived IS NULL OR archived = FALSE)
                """)
                
                async with self.db_manager.session_factory() as session:
                    pg_result = await session.execute(pg_query, {"cutoff_date": cutoff_date})
                    pg_count = pg_result.scalar()
                
                # Count in ClickHouse (today's archived rows)
                today = datetime.now().date()
                ch_query = f"""
                    SELECT COUNT(*) FROM {self.clickhouse_database}.{table_name}_log
                    WHERE toDate(archived_at) = '{today}'
                """
                
                async with ClientSession() as session:
                    client = ChClient(
                        session,
                        url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
                    )
                    ch_result = await client.fetch(ch_query)
                    ch_count = ch_result[0][0] if ch_result else 0
                
                logger.info(f"  {table_name}: PG={pg_count}, CH={ch_count}")
                
                if pg_count != ch_count:
                    logger.error(f"❌ Verification failed for {table_name}: PG={pg_count} != CH={ch_count}")
                    verification_passed = False
                
            except Exception as e:
                logger.error(f"❌ Verification error for {table_name}: {e}", exc_info=True)
                verification_passed = False
        
        return verification_passed
    
    async def _soft_delete_migrated_data(self, cutoff_date: datetime):
        """
        Soft delete (set archived=true) for migrated data in PostgreSQL.
        
        Args:
            cutoff_date: Date cutoff for soft deletion
        """
        logger.info("🗑️  Soft deleting migrated data...")
        
        for table_name in self.tables:
            try:
                timestamp_column = self._get_timestamp_column(table_name.strip())
                
                query = text(f"""
                    UPDATE {table_name}
                    SET archived = TRUE, archived_at = :now
                    WHERE {timestamp_column} < :cutoff_date
                    AND (archived IS NULL OR archived = FALSE)
                """)
                
                async with self.db_manager.session_factory() as session:
                    result = await session.execute(
                        query,
                        {"cutoff_date": cutoff_date, "now": datetime.now()}
                    )
                    await session.commit()
                    
                    logger.info(f"  Soft deleted {result.rowcount} rows from {table_name}")
                    
            except Exception as e:
                logger.error(f"❌ Soft delete error for {table_name}: {e}", exc_info=True)
    
    async def _purge_old_archived_data(self):
        """
        Hard delete (DELETE) archived data older than purge_delay_days.
        
        This runs after soft delete to permanently remove old archived data.
        """
        logger.info("🧹 Purging old archived data...")
        
        purge_cutoff = datetime.now() - timedelta(days=self.purge_delay_days)
        
        for table_name in self.tables:
            try:
                query = text(f"""
                    DELETE FROM {table_name}
                    WHERE archived = TRUE
                    AND archived_at < :purge_cutoff
                """)
                
                async with self.db_manager.session_factory() as session:
                    result = await session.execute(query, {"purge_cutoff": purge_cutoff})
                    await session.commit()
                    
                    if result.rowcount > 0:
                        logger.info(f"  Purged {result.rowcount} rows from {table_name}")
                    
            except Exception as e:
                logger.error(f"❌ Purge error for {table_name}: {e}", exc_info=True)
    
    def _get_timestamp_column(self, table_name: str) -> str:
        """Get the appropriate timestamp column for a table."""
        column_map = {
            "messages": "created_at",
            "conversations": "started_at",
            "events": "created_at",
            "conversation_summaries": "created_at",
        }
        return column_map.get(table_name, "created_at")


# Singleton instance (initialized by worker)
_etl_pipeline: Optional[ETLPipeline] = None


def get_etl_pipeline() -> ETLPipeline:
    """Get or create ETL pipeline instance."""
    global _etl_pipeline
    
    if _etl_pipeline is None:
        db_manager = DatabaseManager(settings.DATABASE_URL)
        
        _etl_pipeline = ETLPipeline(
            db_manager=db_manager,
            clickhouse_host=settings.get("CLICKHOUSE_HOST", "localhost"),
            clickhouse_port=int(settings.get("CLICKHOUSE_PORT", 8123)),
            clickhouse_database=settings.get("CLICKHOUSE_DATABASE", "default"),
        )
    
    return _etl_pipeline


async def run_daily_etl_job(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """
    ARQ worker function for daily ETL job.
    
    This function is called by the ARQ worker scheduler.
    
    Args:
        ctx: ARQ context
        
    Returns:
        Dict with ETL results
    """
    logger.info("📋 Daily ETL job triggered")
    
    try:
        pipeline = get_etl_pipeline()
        results = await pipeline.run_daily_etl()
        
        # Convert results to serializable format
        results_dict = {
            table: {
                "rows_extracted": metrics.rows_extracted,
                "rows_loaded": metrics.rows_loaded,
                "duration_seconds": metrics.duration_seconds,
                "errors": metrics.errors,
            }
            for table, metrics in results.items()
        }
        
        logger.info(f"✅ Daily ETL job completed: {results_dict}")
        
        return {"status": "success", "results": results_dict}
        
    except Exception as e:
        logger.error(f"❌ Daily ETL job failed: {e}", exc_info=True)
        return {"status": "error", "error": str(e)}
