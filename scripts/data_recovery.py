"""
Data Recovery - Restore data from MinIO archives.

This script allows recovering archived data from MinIO back to ClickHouse for analysis.

Use cases:
1. Disaster recovery
2. Historical data analysis
3. Compliance audits
4. Point-in-time recovery

Usage:
    # Recover all data for a specific month
    python scripts/data_recovery.py --table messages --year 2026 --month 1
    
    # List available archives
    python scripts/data_recovery.py --list
    
    # Recover specific archive file
    python scripts/data_recovery.py --file archives/messages_log/2026/01/messages_2026_01.json.gz
"""

import asyncio
import gzip
import json
import logging
import argparse
from datetime import datetime
from typing import List, Dict, Any

from minio import Minio
from minio.error import S3Error
from aiochclient import ChClient
from aiohttp import ClientSession
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.pc.infrastructure.config import settings
from dotenv import load_dotenv

# Load environment
load_dotenv(".env.phase3")
load_dotenv(".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataRecovery:
    """
    Data recovery from MinIO archives to ClickHouse.
    """
    
    def __init__(
        self,
        minio_endpoint: str,
        minio_access_key: str,
        minio_secret_key: str,
        minio_bucket: str,
        minio_secure: bool,
        clickhouse_host: str,
        clickhouse_port: int,
    ):
        # MinIO client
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
    
    async def list_archives(
        self,
        table_name: str = None,
        year: int = None,
        month: int = None
    ) -> List[Dict[str, Any]]:
        """
        List available archives in MinIO.
        
        Args:
            table_name: Optional table filter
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
        
        logger.info(f"📋 Listing archives with prefix: {prefix}")
        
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
                "metadata": stat.metadata if hasattr(stat, 'metadata') else {},
            })
        
        logger.info(f"Found {len(archives)} archives")
        
        for archive in archives:
            logger.info(f"  {archive['object_key']} ({archive['size_mb']:.2f} MB)")
        
        return archives
    
    async def recover_archive(
        self,
        object_key: str,
        target_table: str = None
    ) -> Dict[str, Any]:
        """
        Recover data from a specific archive file.
        
        Args:
            object_key: S3 object key of the archive
            target_table: Optional target table (defaults to table from filename)
            
        Returns:
            Dict with recovery statistics
        """
        logger.info(f"🔄 Recovering archive: {object_key}")
        
        # Extract table name from object key if not provided
        if not target_table:
            # Extract from path: archives/messages_log/2026/01/messages_2026_01.json.gz
            parts = object_key.split("/")
            if len(parts) >= 2:
                target_table = parts[1]  # e.g., "messages_log"
            else:
                raise ValueError("Cannot determine target table from object key")
        
        logger.info(f"  Target table: {target_table}")
        
        # Download and decompress archive
        logger.info("  Downloading from MinIO...")
        response = self.minio_client.get_object(self.bucket, object_key)
        compressed_data = response.read()
        response.close()
        response.release_conn()
        
        logger.info(f"  Downloaded {len(compressed_data) / (1024 * 1024):.2f} MB")
        
        # Decompress
        logger.info("  Decompressing...")
        data_json = gzip.decompress(compressed_data).decode("utf-8")
        data = json.loads(data_json)
        
        logger.info(f"  Loaded {len(data)} records")
        
        # Insert to ClickHouse
        logger.info("  Inserting to ClickHouse...")
        
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            # Transform data to tuples for insertion
            rows = self._transform_for_insert(target_table, data)
            
            # Insert in batches
            batch_size = 10000
            inserted = 0
            
            for i in range(0, len(rows), batch_size):
                batch = rows[i:i + batch_size]
                
                await client.execute(
                    f"INSERT INTO {target_table} VALUES",
                    *batch
                )
                
                inserted += len(batch)
                logger.info(f"    Inserted {inserted}/{len(rows)} rows")
                
                await asyncio.sleep(0.1)
        
        logger.info(f"✅ Recovery complete: {inserted} rows restored")
        
        return {
            "object_key": object_key,
            "target_table": target_table,
            "rows_restored": inserted,
            "compressed_size_mb": len(compressed_data) / (1024 * 1024),
        }
    
    async def recover_by_month(
        self,
        table_name: str,
        year: int,
        month: int
    ) -> Dict[str, Any]:
        """
        Recover all data for a specific table and month.
        
        Args:
            table_name: Name of the table (e.g., "messages")
            year: Year to recover
            month: Month to recover
            
        Returns:
            Dict with recovery statistics
        """
        logger.info(f"🔄 Recovering {table_name} for {year}-{month:02d}")
        
        # Find the archive file
        object_key = f"archives/{table_name}_log/{year}/{month:02d}/{table_name}_{year}_{month:02d}.json.gz"
        
        # Check if it exists
        try:
            self.minio_client.stat_object(self.bucket, object_key)
        except S3Error as e:
            if e.code == "NoSuchKey":
                logger.error(f"❌ Archive not found: {object_key}")
                return {"error": "Archive not found", "object_key": object_key}
            raise
        
        # Recover it
        return await self.recover_archive(object_key, f"{table_name}_log")
    
    def _transform_for_insert(
        self,
        table_name: str,
        data: List[Dict]
    ) -> List[tuple]:
        """
        Transform archived data to tuples for ClickHouse insertion.
        
        Args:
            table_name: Target table name
            data: List of archived records
            
        Returns:
            List of tuples ready for insertion
        """
        # Note: This is a simplified transformation
        # In production, you'd need proper schema mapping
        
        rows = []
        for record in data:
            # Extract the actual data (archives have {data: row} structure)
            row_data = record.get("data", record)
            
            # Convert to tuple based on table schema
            # This is table-specific and should match the ClickHouse schema
            if isinstance(row_data, (list, tuple)):
                rows.append(tuple(row_data))
            else:
                # If it's a dict, extract values in schema order
                # This is a simplified approach
                rows.append(tuple(row_data.values()))
        
        return rows


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Recover data from MinIO archives")
    parser.add_argument("--list", action="store_true", help="List available archives")
    parser.add_argument("--table", help="Table name (e.g., messages)")
    parser.add_argument("--year", type=int, help="Year to recover")
    parser.add_argument("--month", type=int, help="Month to recover (1-12)")
    parser.add_argument("--file", help="Specific archive file to recover")
    
    args = parser.parse_args()
    
    # Create recovery instance
    recovery = DataRecovery(
        minio_endpoint=settings.get("MINIO_ENDPOINT", "minio:9000"),
        minio_access_key=settings.get("MINIO_ACCESS_KEY", "minioadmin"),
        minio_secret_key=settings.get("MINIO_SECRET_KEY", "minioadmin"),
        minio_bucket=settings.get("MINIO_BUCKET_NAME", "agent-system-archives"),
        minio_secure=settings.get("MINIO_SECURE", "false").lower() == "true",
        clickhouse_host=settings.get("CLICKHOUSE_HOST", "localhost"),
        clickhouse_port=int(settings.get("CLICKHOUSE_PORT", 8123)),
    )
    
    if args.list:
        # List archives
        archives = await recovery.list_archives(
            table_name=args.table,
            year=args.year,
            month=args.month
        )
        
        if not archives:
            logger.info("No archives found")
        
    elif args.file:
        # Recover specific file
        result = await recovery.recover_archive(args.file)
        logger.info(f"✅ Recovered: {result}")
        
    elif args.table and args.year and args.month:
        # Recover by month
        result = await recovery.recover_by_month(args.table, args.year, args.month)
        logger.info(f"✅ Recovered: {result}")
        
    else:
        parser.print_help()
        logger.error("❌ Must specify --list, --file, or --table + --year + --month")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
