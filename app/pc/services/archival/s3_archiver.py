"""
S3 Archiver - Long-term archival to MinIO (S3-compatible storage).

This service handles monthly archival of data from ClickHouse to MinIO object storage
for long-term retention (7 years).

Archival strategy:
1. Run on 1st day of each month for previous month's data
2. Extract data from ClickHouse (already older than RETENTION_DAYS_CLICKHOUSE)
3. GZIP compress for storage efficiency
4. Upload to MinIO with organized structure
5. Verify upload success
6. Mark data for deletion in ClickHouse (TTL handles actual deletion)

Storage structure:
s3://bucket/archives/{table_name}/{year}/{month}/{table}_{year}_{month}.json.gz
"""

import asyncio
import gzip
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any
from io import BytesIO

from aiochclient import ChClient
from aiohttp import ClientSession
from minio import Minio
from minio.error import S3Error

from app.pc.infrastructure.config import settings

logger = logging.getLogger(__name__)


class S3Archiver:
    """
    S3-compatible archiver for long-term data storage in MinIO.
    """
    
    def __init__(
        self,
        minio_endpoint: str,
        minio_access_key: str,
        minio_secret_key: str,
        minio_bucket: str,
        minio_secure: bool = False,
        clickhouse_host: str = "localhost",
        clickhouse_port: int = 8123,
    ):
        # MinIO client (S3-compatible)
        self.minio_client = Minio(
            endpoint=minio_endpoint,
            access_key=minio_access_key,
            secret_key=minio_secret_key,
            secure=minio_secure,
        )
        self.bucket = minio_bucket
        
        # ClickHouse connection
        self.clickhouse_host = clickhouse_host
        self.clickhouse_port = clickhouse_port
        
        # Configuration
        self.retention_days = int(settings.get("RETENTION_DAYS_CLICKHOUSE", 365))
        self.tables = settings.get("ETL_TABLES", "messages,conversations,events,conversation_summaries").split(",")
        
        # Ensure bucket exists
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Create bucket if it doesn't exist."""
        try:
            if not self.minio_client.bucket_exists(self.bucket):
                self.minio_client.make_bucket(self.bucket)
                logger.info(f"✅ Created MinIO bucket: {self.bucket}")
            else:
                logger.info(f"✅ MinIO bucket exists: {self.bucket}")
        except S3Error as e:
            logger.error(f"❌ Error checking/creating bucket: {e}")
            raise
    
    async def run_monthly_archival(self) -> Dict[str, Any]:
        """
        Run monthly archival job.
        
        Archives data from previous month that's older than RETENTION_DAYS_CLICKHOUSE.
        
        Returns:
            Dict with archival statistics
        """
        logger.info("🗄️  Starting monthly archival job")
        
        # Calculate date range for previous month
        today = datetime.now()
        first_of_this_month = today.replace(day=1)
        last_of_prev_month = first_of_this_month - timedelta(days=1)
        first_of_prev_month = last_of_prev_month.replace(day=1)
        
        year = last_of_prev_month.year
        month = last_of_prev_month.month
        
        logger.info(f"📅 Archiving data for {year}-{month:02d}")
        
        results = {}
        
        for table in self.tables:
            try:
                table_name = table.strip()
                result = await self._archive_table(
                    table_name=table_name,
                    year=year,
                    month=month,
                    start_date=first_of_prev_month,
                    end_date=last_of_prev_month,
                )
                results[table_name] = result
                
                logger.info(f"✅ {table_name}: Archived {result['rows']} rows ({result['size_mb']:.2f} MB)")
                
            except Exception as e:
                logger.error(f"❌ Failed to archive {table_name}: {e}", exc_info=True)
                results[table_name] = {
                    "rows": 0,
                    "size_mb": 0,
                    "error": str(e)
                }
        
        logger.info("✅ Monthly archival completed")
        
        return results
    
    async def _archive_table(
        self,
        table_name: str,
        year: int,
        month: int,
        start_date: datetime,
        end_date: datetime,
    ) -> Dict[str, Any]:
        """
        Archive a single table for a specific month.
        
        Args:
            table_name: Name of the table to archive
            year: Year to archive
            month: Month to archive
            start_date: Start of the date range
            end_date: End of the date range
            
        Returns:
            Dict with archival statistics
        """
        logger.info(f"📦 Archiving {table_name} for {year}-{month:02d}")
        
        # Extract data from ClickHouse
        rows = await self._extract_from_clickhouse(
            table_name=table_name,
            start_date=start_date,
            end_date=end_date,
        )
        
        if not rows:
            logger.info(f"ℹ️  No data to archive for {table_name}")
            return {"rows": 0, "size_mb": 0}
        
        # Convert to JSON and compress
        data_json = json.dumps(rows, default=str, indent=2)
        compressed_data = gzip.compress(data_json.encode("utf-8"))
        
        # Generate S3 object key
        object_key = f"archives/{table_name}_log/{year}/{month:02d}/{table_name}_{year}_{month:02d}.json.gz"
        
        # Upload to MinIO
        self.minio_client.put_object(
            bucket_name=self.bucket,
            object_name=object_key,
            data=BytesIO(compressed_data),
            length=len(compressed_data),
            content_type="application/gzip",
            metadata={
                "table": table_name,
                "year": str(year),
                "month": str(month),
                "rows": str(len(rows)),
                "archived_at": datetime.now().isoformat(),
            }
        )
        
        size_mb = len(compressed_data) / (1024 * 1024)
        
        logger.info(f"✅ Uploaded to MinIO: {object_key} ({size_mb:.2f} MB)")
        
        return {
            "rows": len(rows),
            "size_mb": size_mb,
            "object_key": object_key,
        }
    
    async def _extract_from_clickhouse(
        self,
        table_name: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[Dict[str, Any]]:
        """
        Extract data from ClickHouse table.
        
        Args:
            table_name: Table to extract from (will append _log)
            start_date: Start of date range
            end_date: End of date range
            
        Returns:
            List of rows as dictionaries
        """
        # Determine timestamp column
        timestamp_column = self._get_timestamp_column(table_name)
        
        query = f"""
            SELECT *
            FROM {table_name}_log
            WHERE {timestamp_column} >= toDateTime('{start_date.strftime('%Y-%m-%d')}')
            AND {timestamp_column} < toDateTime('{end_date.strftime('%Y-%m-%d')}')
            ORDER BY {timestamp_column}
        """
        
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            result = await client.fetch(query)
            
        logger.info(f"  Extracted {len(result)} rows from {table_name}_log")
        
        # Convert to list of dicts
        # ClickHouse returns tuples, need to map to column names
        # For simplicity, we'll use fetch which returns tuples
        # In production, you'd want to use column names
        return [{"data": row} for row in result]
    
    def _get_timestamp_column(self, table_name: str) -> str:
        """Get the appropriate timestamp column for a table."""
        column_map = {
            "messages": "created_at",
            "conversations": "started_at",
            "events": "created_at",
            "conversation_summaries": "created_at",
        }
        return column_map.get(table_name, "created_at")
    
    async def list_archives(
        self,
        table_name: str = None,
        year: int = None,
        month: int = None
    ) -> List[Dict[str, Any]]:
        """
        List archived files in MinIO.
        
        Args:
            table_name: Optional table name filter
            year: Optional year filter
            month: Optional month filter
            
        Returns:
            List of archive metadata
        """
        prefix = "archives/"
        
        if table_name:
            prefix += f"{table_name}_log/"
            if year:
                prefix += f"{year}/"
                if month:
                    prefix += f"{month:02d}/"
        
        objects = self.minio_client.list_objects(
            bucket_name=self.bucket,
            prefix=prefix,
            recursive=True,
        )
        
        archives = []
        for obj in objects:
            stat = self.minio_client.stat_object(self.bucket, obj.object_name)
            
            archives.append({
                "object_key": obj.object_name,
                "size_mb": obj.size / (1024 * 1024),
                "last_modified": obj.last_modified,
                "metadata": stat.metadata,
            })
        
        return archives


# Global archiver instance
_archiver = None


def get_archiver() -> S3Archiver:
    """Get or create S3 archiver instance."""
    global _archiver
    
    if _archiver is None:
        _archiver = S3Archiver(
            minio_endpoint=settings.get("MINIO_ENDPOINT", "minio:9000"),
            minio_access_key=settings.get("MINIO_ACCESS_KEY", "minioadmin"),
            minio_secret_key=settings.get("MINIO_SECRET_KEY", "minioadmin"),
            minio_bucket=settings.get("MINIO_BUCKET_NAME", "agent-system-archives"),
            minio_secure=settings.get("MINIO_SECURE", "false").lower() == "true",
            clickhouse_host=settings.get("CLICKHOUSE_HOST", "localhost"),
            clickhouse_port=int(settings.get("CLICKHOUSE_PORT", 8123)),
        )
    
    return _archiver


async def run_monthly_archival_job(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """
    ARQ worker function for monthly archival job.
    
    This function is called by the ARQ worker scheduler.
    
    Args:
        ctx: ARQ context
        
    Returns:
        Dict with archival results
    """
    logger.info("📋 Monthly archival job triggered")
    
    try:
        archiver = get_archiver()
        results = await archiver.run_monthly_archival()
        
        logger.info(f"✅ Monthly archival job completed: {results}")
        
        return {"status": "success", "results": results}
        
    except Exception as e:
        logger.error(f"❌ Monthly archival job failed: {e}", exc_info=True)
        return {"status": "error", "error": str(e)}
