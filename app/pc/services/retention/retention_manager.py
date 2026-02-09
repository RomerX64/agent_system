"""
Retention Manager - Configurable data retention policies.

This service enforces data retention policies across all storage layers:
- PostgreSQL: Hot storage (default: 30 days)
- ClickHouse: Cold storage (default: 365 days)
- MinIO: Archive storage (default: 7 years / 2555 days)

Retention enforcement:
1. Check data age across all databases
2. Delete data older than retention policy
3. Log all deletions for audit trail
4. Alert on policy violations

Configuration via environment variables:
- RETENTION_DAYS_POSTGRES
- RETENTION_DAYS_CLICKHOUSE  
- RETENTION_DAYS_MINIO
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List
from dataclasses import dataclass

from sqlalchemy import text
from aiochclient import ChClient
from aiohttp import ClientSession
from minio import Minio
from minio.error import S3Error

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings

logger = logging.getLogger(__name__)


@dataclass
class RetentionPolicy:
    """Data retention policy configuration."""
    storage_type: str  # postgres, clickhouse, minio
    retention_days: int
    tables: List[str]
    
    def cutoff_date(self) -> datetime:
        """Calculate cutoff date for this policy."""
        return datetime.now() - timedelta(days=self.retention_days)


class RetentionManager:
    """
    Manager for enforcing data retention policies.
    """
    
    def __init__(
        self,
        db_manager: DatabaseManager,
        clickhouse_host: str,
        clickhouse_port: int,
        minio_endpoint: str,
        minio_access_key: str,
        minio_secret_key: str,
        minio_bucket: str,
        minio_secure: bool = False,
    ):
        self.db_manager = db_manager
        self.clickhouse_host = clickhouse_host
        self.clickhouse_port = clickhouse_port
        
        # MinIO client
        self.minio_client = Minio(
            endpoint=minio_endpoint,
            access_key=minio_access_key,
            secret_key=minio_secret_key,
            secure=minio_secure,
        )
        self.minio_bucket = minio_bucket
        
        # Load retention policies
        self.policies = self._load_policies()
        
    def _load_policies(self) -> List[RetentionPolicy]:
        """Load retention policies from configuration."""
        tables = settings.get("ETL_TABLES", "messages,conversations,events,conversation_summaries").split(",")
        tables = [t.strip() for t in tables]
        
        return [
            RetentionPolicy(
                storage_type="postgres",
                retention_days=int(settings.get("RETENTION_DAYS_POSTGRES", 30)),
                tables=tables,
            ),
            RetentionPolicy(
                storage_type="clickhouse",
                retention_days=int(settings.get("RETENTION_DAYS_CLICKHOUSE", 365)),
                tables=[f"{t}_log" for t in tables],
            ),
            RetentionPolicy(
                storage_type="minio",
                retention_days=int(settings.get("RETENTION_DAYS_MINIO", 2555)),
                tables=tables,
            ),
        ]
    
    async def enforce_all_policies(self) -> Dict[str, Any]:
        """
        Enforce all retention policies.
        
        Returns:
            Dict with enforcement results
        """
        logger.info("🧹 Starting retention policy enforcement")
        
        results = {}
        
        for policy in self.policies:
            try:
                logger.info(f"📋 Enforcing {policy.storage_type} policy ({policy.retention_days} days)")
                
                if policy.storage_type == "postgres":
                    result = await self._enforce_postgres_policy(policy)
                elif policy.storage_type == "clickhouse":
                    result = await self._enforce_clickhouse_policy(policy)
                elif policy.storage_type == "minio":
                    result = await self._enforce_minio_policy(policy)
                else:
                    result = {"error": f"Unknown storage type: {policy.storage_type}"}
                
                results[policy.storage_type] = result
                
                logger.info(f"✅ {policy.storage_type}: {result}")
                
            except Exception as e:
                logger.error(f"❌ Failed to enforce {policy.storage_type} policy: {e}", exc_info=True)
                results[policy.storage_type] = {"error": str(e)}
        
        logger.info("✅ Retention policy enforcement completed")
        
        return results
    
    async def _enforce_postgres_policy(self, policy: RetentionPolicy) -> Dict[str, int]:
        """
        Enforce retention policy for PostgreSQL.
        
        Note: Only deletes rows that are already archived=true.
        Does NOT delete active data.
        
        Args:
            policy: Retention policy to enforce
            
        Returns:
            Dict mapping table names to rows deleted
        """
        cutoff_date = policy.cutoff_date()
        results = {}
        
        logger.info(f"  PostgreSQL cutoff: {cutoff_date.isoformat()}")
        
        for table in policy.tables:
            try:
                # Only delete archived rows older than cutoff
                query = text(f"""
                    DELETE FROM {table}
                    WHERE archived = TRUE
                    AND archived_at < :cutoff_date
                """)
                
                async with self.db_manager.session_factory() as session:
                    result = await session.execute(query, {"cutoff_date": cutoff_date})
                    await session.commit()
                    
                    rows_deleted = result.rowcount
                    results[table] = rows_deleted
                    
                    if rows_deleted > 0:
                        logger.info(f"    Deleted {rows_deleted} rows from {table}")
                    
            except Exception as e:
                logger.error(f"❌ Error enforcing policy for {table}: {e}", exc_info=True)
                results[table] = 0
        
        return results
    
    async def _enforce_clickhouse_policy(self, policy: RetentionPolicy) -> Dict[str, int]:
        """
        Enforce retention policy for ClickHouse.
        
        Note: ClickHouse TTL automatically deletes old data.
        This method is for manual enforcement if needed.
        
        Args:
            policy: Retention policy to enforce
            
        Returns:
            Dict mapping table names to rows deleted
        """
        cutoff_date = policy.cutoff_date()
        results = {}
        
        logger.info(f"  ClickHouse cutoff: {cutoff_date.isoformat()}")
        logger.info(f"  ℹ️  ClickHouse uses automatic TTL - manual deletion not needed")
        
        # ClickHouse TTL handles this automatically
        # We can verify the TTL is working correctly
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            for table in policy.tables:
                try:
                    # Count rows that should have been deleted by TTL
                    timestamp_column = self._get_timestamp_column(table)
                    
                    query = f"""
                        SELECT COUNT(*) FROM {table}
                        WHERE {timestamp_column} < toDateTime('{cutoff_date.strftime('%Y-%m-%d')}')
                    """
                    
                    result = await client.fetch(query)
                    count = result[0][0] if result else 0
                    
                    results[table] = count
                    
                    if count > 0:
                        logger.warning(f"    ⚠️  {table} has {count} rows older than retention policy (TTL pending?)")
                    else:
                        logger.info(f"    ✅ {table} has no expired data")
                    
                except Exception as e:
                    logger.error(f"❌ Error checking {table}: {e}", exc_info=True)
                    results[table] = -1
        
        return results
    
    async def _enforce_minio_policy(self, policy: RetentionPolicy) -> Dict[str, int]:
        """
        Enforce retention policy for MinIO.
        
        Deletes archive files older than retention policy.
        
        Args:
            policy: Retention policy to enforce
            
        Returns:
            Dict mapping table names to files deleted
        """
        cutoff_date = policy.cutoff_date()
        results = {}
        
        logger.info(f"  MinIO cutoff: {cutoff_date.isoformat()}")
        
        for table in policy.tables:
            try:
                prefix = f"archives/{table}_log/"
                
                # List all objects for this table
                objects = self.minio_client.list_objects(
                    bucket_name=self.minio_bucket,
                    prefix=prefix,
                    recursive=True,
                )
                
                deleted_count = 0
                
                for obj in objects:
                    # Check if object is older than cutoff
                    if obj.last_modified < cutoff_date:
                        self.minio_client.remove_object(
                            bucket_name=self.minio_bucket,
                            object_name=obj.object_name,
                        )
                        deleted_count += 1
                        logger.info(f"    Deleted {obj.object_name}")
                
                results[table] = deleted_count
                
                if deleted_count > 0:
                    logger.info(f"    Deleted {deleted_count} archive files for {table}_log")
                
            except S3Error as e:
                logger.error(f"❌ S3 error for {table}: {e}", exc_info=True)
                results[table] = 0
            except Exception as e:
                logger.error(f"❌ Error enforcing policy for {table}: {e}", exc_info=True)
                results[table] = 0
        
        return results
    
    def _get_timestamp_column(self, table_name: str) -> str:
        """Get the appropriate timestamp column for a table."""
        column_map = {
            "messages_log": "created_at",
            "conversations_log": "started_at",
            "events_log": "created_at",
            "conversation_summaries_log": "created_at",
        }
        return column_map.get(table_name, "created_at")
    
    async def get_retention_status(self) -> Dict[str, Any]:
        """
        Get current status of data retention across all storage layers.
        
        Returns:
            Dict with data age statistics per storage layer
        """
        status = {}
        
        # PostgreSQL status
        async with self.db_manager.session_factory() as session:
            for table in self.policies[0].tables:
                try:
                    query = text(f"""
                        SELECT 
                            COUNT(*) as total,
                            COUNT(CASE WHEN archived = TRUE THEN 1 END) as archived,
                            MIN(created_at) as oldest,
                            MAX(created_at) as newest
                        FROM {table}
                    """)
                    
                    result = await session.execute(query)
                    row = result.fetchone()
                    
                    status[f"postgres_{table}"] = {
                        "total": row[0] if row else 0,
                        "archived": row[1] if row else 0,
                        "oldest": row[2].isoformat() if row and row[2] else None,
                        "newest": row[3].isoformat() if row and row[3] else None,
                    }
                except Exception as e:
                    logger.error(f"Error getting status for {table}: {e}")
        
        # ClickHouse status
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            for table in self.policies[1].tables:
                try:
                    timestamp_column = self._get_timestamp_column(table)
                    
                    query = f"""
                        SELECT 
                            COUNT(*) as total,
                            MIN({timestamp_column}) as oldest,
                            MAX({timestamp_column}) as newest
                        FROM {table}
                    """
                    
                    result = await client.fetch(query)
                    row = result[0] if result else None
                    
                    status[f"clickhouse_{table}"] = {
                        "total": row[0] if row else 0,
                        "oldest": str(row[1]) if row and row[1] else None,
                        "newest": str(row[2]) if row and row[2] else None,
                    }
                except Exception as e:
                    logger.error(f"Error getting status for {table}: {e}")
        
        return status


# Global retention manager instance
_retention_manager = None


def get_retention_manager() -> RetentionManager:
    """Get or create retention manager instance."""
    global _retention_manager
    
    if _retention_manager is None:
        db_manager = DatabaseManager(settings.DATABASE_URL)
        
        _retention_manager = RetentionManager(
            db_manager=db_manager,
            clickhouse_host=settings.get("CLICKHOUSE_HOST", "localhost"),
            clickhouse_port=int(settings.get("CLICKHOUSE_PORT", 8123)),
            minio_endpoint=settings.get("MINIO_ENDPOINT", "minio:9000"),
            minio_access_key=settings.get("MINIO_ACCESS_KEY", "minioadmin"),
            minio_secret_key=settings.get("MINIO_SECRET_KEY", "minioadmin"),
            minio_bucket=settings.get("MINIO_BUCKET_NAME", "agent-system-archives"),
            minio_secure=settings.get("MINIO_SECURE", "false").lower() == "true",
        )
    
    return _retention_manager


async def run_retention_enforcement_job(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """
    ARQ worker function for retention policy enforcement.
    
    This function is called by the ARQ worker scheduler (daily).
    
    Args:
        ctx: ARQ context
        
    Returns:
        Dict with enforcement results
    """
    logger.info("📋 Retention enforcement job triggered")
    
    try:
        manager = get_retention_manager()
        results = await manager.enforce_all_policies()
        
        logger.info(f"✅ Retention enforcement job completed: {results}")
        
        return {"status": "success", "results": results}
        
    except Exception as e:
        logger.error(f"❌ Retention enforcement job failed: {e}", exc_info=True)
        return {"status": "error", "error": str(e)}
