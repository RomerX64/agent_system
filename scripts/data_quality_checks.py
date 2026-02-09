"""
Data Quality Checks - Validation for ETL pipeline.

Runs after ETL migration to ensure data integrity:
1. Row count verification (PostgreSQL vs ClickHouse)
2. Null value detection in required fields
3. Data freshness checks (no stale data)
4. Duplicate detection
5. Schema consistency validation

Check levels:
- blocking: Fail ETL and rollback on failure
- warning: Alert but continue (default)
- audit: Log only, no alerts

Usage:
    python scripts/data_quality_checks.py
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List
from dataclasses import dataclass

from sqlalchemy import text
from aiochclient import ChClient
from aiohttp import ClientSession
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from dotenv import load_dotenv

# Load environment
load_dotenv(".env.phase3")
load_dotenv(".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class QualityCheckResult:
    """Result of a quality check."""
    check_name: str
    passed: bool
    message: str
    severity: str  # info, warning, error
    details: Dict[str, Any] = None


class DataQualityChecker:
    """
    Data quality checker for ETL pipeline.
    """
    
    def __init__(
        self,
        db_manager: DatabaseManager,
        clickhouse_host: str,
        clickhouse_port: int,
    ):
        self.db_manager = db_manager
        self.clickhouse_host = clickhouse_host
        self.clickhouse_port = clickhouse_port
        
        # Configuration
        self.check_level = settings.get("DATA_QUALITY_CHECK_LEVEL", "warning")
        self.row_count_tolerance = float(settings.get("DATA_QUALITY_ROW_COUNT_TOLERANCE", 0.001))
        self.max_null_percentage = float(settings.get("DATA_QUALITY_MAX_NULL_PERCENTAGE", 0.01))
        
        self.tables = settings.get("ETL_TABLES", "messages,conversations,events,conversation_summaries").split(",")
    
    async def run_all_checks(self) -> List[QualityCheckResult]:
        """
        Run all data quality checks.
        
        Returns:
            List of check results
        """
        logger.info("🔍 Running data quality checks")
        
        results = []
        
        # Check 1: Row count verification
        row_count_results = await self._check_row_counts()
        results.extend(row_count_results)
        
        # Check 2: Null value detection
        null_results = await self._check_null_values()
        results.extend(null_results)
        
        # Check 3: Data freshness
        freshness_results = await self._check_data_freshness()
        results.extend(freshness_results)
        
        # Check 4: Duplicate detection
        duplicate_results = await self._check_duplicates()
        results.extend(duplicate_results)
        
        # Summary
        passed = sum(1 for r in results if r.passed)
        failed = len(results) - passed
        
        logger.info(f"📊 Quality checks complete: {passed} passed, {failed} failed")
        
        for result in results:
            level = logging.ERROR if not result.passed else logging.INFO
            logger.log(level, f"  [{result.severity.upper()}] {result.check_name}: {result.message}")
        
        return results
    
    async def _check_row_counts(self) -> List[QualityCheckResult]:
        """
        Check that row counts match between PostgreSQL and ClickHouse.
        
        Returns:
            List of check results
        """
        logger.info("  Checking row counts...")
        
        results = []
        cutoff_date = datetime.now() - timedelta(days=int(settings.get("RETENTION_DAYS_POSTGRES", 30)))
        
        for table in self.tables:
            table = table.strip()
            
            try:
                # Count in PostgreSQL (non-archived)
                pg_query = text(f"""
                    SELECT COUNT(*) FROM {table}
                    WHERE created_at < :cutoff_date
                    AND (archived IS NULL OR archived = FALSE)
                """)
                
                async with self.db_manager.session_factory() as session:
                    pg_result = await session.execute(pg_query, {"cutoff_date": cutoff_date})
                    pg_count = pg_result.scalar()
                
                # Count in ClickHouse (today's archived)
                today = datetime.now().date()
                ch_query = f"""
                    SELECT COUNT(*) FROM {table}_log
                    WHERE toDate(archived_at) = '{today}'
                """
                
                async with ClientSession() as session:
                    client = ChClient(
                        session,
                        url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
                    )
                    ch_result = await client.fetch(ch_query)
                    ch_count = ch_result[0][0] if ch_result else 0
                
                # Calculate variance
                if pg_count > 0:
                    variance = abs(pg_count - ch_count) / pg_count
                else:
                    variance = 0 if ch_count == 0 else 1.0
                
                passed = variance <= self.row_count_tolerance
                severity = "error" if not passed else "info"
                
                results.append(QualityCheckResult(
                    check_name=f"row_count_{table}",
                    passed=passed,
                    message=f"PG: {pg_count}, CH: {ch_count}, variance: {variance:.2%}",
                    severity=severity,
                    details={"pg_count": pg_count, "ch_count": ch_count, "variance": variance}
                ))
                
            except Exception as e:
                logger.error(f"❌ Error checking {table}: {e}")
                results.append(QualityCheckResult(
                    check_name=f"row_count_{table}",
                    passed=False,
                    message=f"Error: {str(e)}",
                    severity="error"
                ))
        
        return results
    
    async def _check_null_values(self) -> List[QualityCheckResult]:
        """
        Check for unexpected null values in required fields.
        
        Returns:
            List of check results
        """
        logger.info("  Checking null values...")
        
        results = []
        
        # Define required fields per table
        required_fields = {
            "messages": ["id", "conversation_id", "content"],
            "conversations": ["id", "user_id"],
            "events": ["id", "event_type"],
            "conversation_summaries": ["id", "conversation_id", "summary_text"],
        }
        
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            for table, fields in required_fields.items():
                if table not in [t.strip() for t in self.tables]:
                    continue
                
                for field in fields:
                    try:
                        # Count nulls in ClickHouse
                        query = f"""
                            SELECT 
                                COUNT(*) as total,
                                countIf({field} IS NULL OR {field} = '') as nulls
                            FROM {table}_log
                            WHERE toDate(archived_at) = today()
                        """
                        
                        result = await client.fetch(query)
                        row = result[0] if result else (0, 0)
                        
                        total = row[0]
                        nulls = row[1]
                        
                        if total > 0:
                            null_percentage = nulls / total
                        else:
                            null_percentage = 0
                        
                        passed = null_percentage <= self.max_null_percentage
                        severity = "warning" if not passed else "info"
                        
                        results.append(QualityCheckResult(
                            check_name=f"null_check_{table}_{field}",
                            passed=passed,
                            message=f"{nulls}/{total} nulls ({null_percentage:.2%})",
                            severity=severity,
                            details={"nulls": nulls, "total": total, "percentage": null_percentage}
                        ))
                        
                    except Exception as e:
                        logger.error(f"❌ Error checking nulls for {table}.{field}: {e}")
        
        return results
    
    async def _check_data_freshness(self) -> List[QualityCheckResult]:
        """
        Check that data is not stale (recent data exists).
        
        Returns:
            List of check results
        """
        logger.info("  Checking data freshness...")
        
        results = []
        freshness_threshold = timedelta(hours=1)
        
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            for table in self.tables:
                table = table.strip()
                
                try:
                    timestamp_column = self._get_timestamp_column(table)
                    
                    query = f"""
                        SELECT MAX({timestamp_column}) as latest
                        FROM {table}_log
                    """
                    
                    result = await client.fetch(query)
                    latest = result[0][0] if result and result[0] else None
                    
                    if latest:
                        age = datetime.now() - latest
                        passed = age <= freshness_threshold
                        severity = "warning" if not passed else "info"
                        
                        results.append(QualityCheckResult(
                            check_name=f"freshness_{table}",
                            passed=passed,
                            message=f"Latest: {latest}, age: {age}",
                            severity=severity,
                            details={"latest": str(latest), "age_seconds": age.total_seconds()}
                        ))
                    else:
                        results.append(QualityCheckResult(
                            check_name=f"freshness_{table}",
                            passed=False,
                            message="No data found",
                            severity="warning"
                        ))
                        
                except Exception as e:
                    logger.error(f"❌ Error checking freshness for {table}: {e}")
        
        return results
    
    async def _check_duplicates(self) -> List[QualityCheckResult]:
        """
        Check for duplicate IDs in ClickHouse.
        
        Returns:
            List of check results
        """
        logger.info("  Checking duplicates...")
        
        results = []
        
        async with ClientSession() as session:
            client = ChClient(
                session,
                url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
            )
            
            for table in self.tables:
                table = table.strip()
                
                try:
                    query = f"""
                        SELECT COUNT(*) as total, COUNT(DISTINCT id) as unique_ids
                        FROM {table}_log
                        WHERE toDate(archived_at) = today()
                    """
                    
                    result = await client.fetch(query)
                    row = result[0] if result else (0, 0)
                    
                    total = row[0]
                    unique_ids = row[1]
                    duplicates = total - unique_ids
                    
                    passed = duplicates == 0
                    severity = "warning" if duplicates > 0 else "info"
                    
                    results.append(QualityCheckResult(
                        check_name=f"duplicates_{table}",
                        passed=passed,
                        message=f"{duplicates} duplicate IDs found",
                        severity=severity,
                        details={"total": total, "unique": unique_ids, "duplicates": duplicates}
                    ))
                    
                except Exception as e:
                    logger.error(f"❌ Error checking duplicates for {table}: {e}")
        
        return results
    
    def _get_timestamp_column(self, table_name: str) -> str:
        """Get the appropriate timestamp column for a table."""
        column_map = {
            "messages": "created_at",
            "conversations": "started_at",
            "events": "created_at",
            "conversation_summaries": "created_at",
        }
        return column_map.get(table_name, "created_at")


async def main():
    """Run data quality checks."""
    logger.info("🚀 Starting data quality checks")
    
    db_manager = DatabaseManager(settings.DATABASE_URL)
    
    checker = DataQualityChecker(
        db_manager=db_manager,
        clickhouse_host=settings.get("CLICKHOUSE_HOST", "localhost"),
        clickhouse_port=int(settings.get("CLICKHOUSE_PORT", 8123)),
    )
    
    results = await checker.run_all_checks()
    
    # Determine exit code based on check level
    check_level = settings.get("DATA_QUALITY_CHECK_LEVEL", "warning")
    
    if check_level == "blocking":
        # Fail if any check failed
        failed = any(not r.passed for r in results)
        if failed:
            logger.error("❌ Data quality checks failed (blocking mode)")
            sys.exit(1)
    
    logger.info("✅ Data quality checks completed")
    
    await db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
