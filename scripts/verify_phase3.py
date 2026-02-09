"""
Phase 3 Verification Script

Checks all Phase 3 components are properly installed and configured.

Usage:
    python scripts/verify_phase3.py
"""

import asyncio
import logging
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


class Phase3Verifier:
    """Verification suite for Phase 3."""
    
    def __init__(self):
        self.checks_passed = 0
        self.checks_failed = 0
        self.warnings = []
    
    def check(self, name: str, condition: bool, error_msg: str = None):
        """Run a verification check."""
        if condition:
            logger.info(f"✅ {name}")
            self.checks_passed += 1
            return True
        else:
            logger.error(f"❌ {name}")
            if error_msg:
                logger.error(f"   {error_msg}")
            self.checks_failed += 1
            return False
    
    def warn(self, message: str):
        """Add a warning."""
        logger.warning(f"⚠️  {message}")
        self.warnings.append(message)
    
    def verify_files(self):
        """Check that all required files exist."""
        logger.info("\n📁 Checking Files...")
        
        files = [
            ".env.phase3",
            "core/engine/etl_pipeline.py",
            "app/pc/workers/stream_processor.py",
            "app/pc/services/archival/s3_archiver.py",
            "app/pc/services/retention/retention_manager.py",
            "scripts/setup_clickhouse_etl.py",
            "scripts/add_archived_columns.py",
            "scripts/data_quality_checks.py",
            "scripts/data_recovery.py",
            "grafana/dashboards/etl_pipeline.json",
            "tests/test_etl_pipeline.py",
            "PHASE3_README.md",
            "PHASE3_QUICKSTART.md",
        ]
        
        for file in files:
            path = Path(file)
            self.check(
                f"File exists: {file}",
                path.exists(),
                f"Run the implementation script to create this file"
            )
    
    def verify_dependencies(self):
        """Check that required Python packages are installed."""
        logger.info("\n📦 Checking Dependencies...")
        
        packages = [
            ("minio", "MinIO S3 client"),
            ("aiochclient", "ClickHouse async client"),
            ("sqlalchemy", "Database ORM"),
            ("redis", "Redis client"),
            ("arq", "Task queue"),
        ]
        
        for package, description in packages:
            try:
                __import__(package.replace("-", "_"))
                self.check(f"Package installed: {package}", True)
            except ImportError:
                self.check(
                    f"Package installed: {package}",
                    False,
                    f"Run: pip install {package}"
                )
    
    def verify_docker_services(self):
        """Check that Docker services are defined."""
        logger.info("\n🐳 Checking Docker Configuration...")
        
        try:
            with open("docker-compose.yml") as f:
                content = f.read()
                
            services = ["minio", "clickhouse", "postgres", "redis", "worker"]
            
            for service in services:
                self.check(
                    f"Service defined: {service}",
                    service in content,
                    f"Service {service} not found in docker-compose.yml"
                )
            
            # Check MinIO configuration
            self.check(
                "MinIO configured with volumes",
                "minio_data" in content,
                "MinIO volume not configured"
            )
            
        except FileNotFoundError:
            self.check("docker-compose.yml exists", False, "File not found")
    
    def verify_env_configuration(self):
        """Check environment configuration."""
        logger.info("\n⚙️  Checking Environment Configuration...")
        
        required_vars = [
            "MINIO_ENDPOINT",
            "MINIO_ACCESS_KEY",
            "MINIO_SECRET_KEY",
            "MINIO_BUCKET_NAME",
            "ETL_SCHEDULE_HOUR",
            "RETENTION_DAYS_POSTGRES",
            "RETENTION_DAYS_CLICKHOUSE",
            "STREAM_BUFFER_WINDOW_SECONDS",
        ]
        
        try:
            with open(".env.phase3") as f:
                content = f.read()
            
            for var in required_vars:
                exists = var in content
                if exists:
                    self.check(f"Variable defined: {var}", True)
                else:
                    self.warn(f"Variable not found: {var} (may use default)")
        
        except FileNotFoundError:
            self.check(".env.phase3 exists", False, "Run setup to create this file")
    
    async def verify_postgres_schema(self):
        """Check PostgreSQL schema has archived columns."""
        logger.info("\n🗄️  Checking PostgreSQL Schema...")
        
        try:
            from app.pc.infrastructure.database import DatabaseManager
            from app.pc.infrastructure.config import settings
            from sqlalchemy import text
            
            db_manager = DatabaseManager(settings.DATABASE_URL)
            
            tables = ["messages", "conversations", "events", "conversation_summaries"]
            
            async with db_manager.session_factory() as session:
                for table in tables:
                    # Check if table exists
                    table_check = text(f"""
                        SELECT EXISTS (
                            SELECT FROM information_schema.tables 
                            WHERE table_name = '{table}'
                        )
                    """)
                    result = await session.execute(table_check)
                    table_exists = result.scalar()
                    
                    if not table_exists:
                        self.warn(f"Table '{table}' not found (may not be created yet)")
                        continue
                    
                    # Check for archived columns
                    column_check = text(f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = '{table}' 
                        AND column_name IN ('archived', 'archived_at')
                    """)
                    result = await session.execute(column_check)
                    columns = {row[0] for row in result.fetchall()}
                    
                    self.check(
                        f"Table {table} has archived columns",
                        len(columns) == 2,
                        "Run: python scripts/add_archived_columns.py"
                    )
            
            await db_manager.close()
            
        except Exception as e:
            self.warn(f"Could not verify PostgreSQL schema: {e}")
            self.warn("Ensure PostgreSQL is running and accessible")
    
    async def verify_clickhouse_schema(self):
        """Check ClickHouse schema has ETL tables."""
        logger.info("\n📊 Checking ClickHouse Schema...")
        
        try:
            from aiochclient import ChClient
            from aiohttp import ClientSession
            from app.pc.infrastructure.config import settings
            
            host = settings.get("CLICKHOUSE_HOST", "localhost")
            port = int(settings.get("CLICKHOUSE_PORT", 8123))
            
            async with ClientSession() as session:
                client = ChClient(session, url=f"http://{host}:{port}")
                
                tables = ["messages_log", "conversations_log", "events_log", "conversation_summaries_log"]
                
                result = await client.fetch("SHOW TABLES")
                existing_tables = {row[0] for row in result}
                
                for table in tables:
                    self.check(
                        f"ClickHouse table exists: {table}",
                        table in existing_tables,
                        "Run: python scripts/setup_clickhouse_etl.py"
                    )
            
        except Exception as e:
            self.warn(f"Could not verify ClickHouse schema: {e}")
            self.warn("Ensure ClickHouse is running and accessible")
    
    def verify_worker_integration(self):
        """Check worker is configured for Phase 3."""
        logger.info("\n⚙️  Checking Worker Integration...")
        
        try:
            with open("app/pc/workers/main.py") as f:
                content = f.read()
            
            checks = [
                ("ETL import", "from core.engine.etl_pipeline import"),
                ("Stream processor import", "from app.pc.workers.stream_processor import"),
                ("Archival import", "from app.pc.services.archival"),
                ("Retention import", "from app.pc.services.retention"),
                ("ETL cron job", "run_daily_etl_job"),
                ("Archival cron job", "run_monthly_archival_job"),
                ("Retention cron job", "run_retention_enforcement_job"),
            ]
            
            for name, pattern in checks:
                self.check(
                    f"Worker has {name}",
                    pattern in content,
                    f"Worker not properly integrated"
                )
            
        except FileNotFoundError:
            self.check("app/pc/workers/main.py exists", False)
    
    def print_summary(self):
        """Print verification summary."""
        logger.info("\n" + "="*60)
        logger.info("📊 VERIFICATION SUMMARY")
        logger.info("="*60)
        
        total = self.checks_passed + self.checks_failed
        success_rate = (self.checks_passed / total * 100) if total > 0 else 0
        
        logger.info(f"✅ Checks Passed: {self.checks_passed}/{total} ({success_rate:.1f}%)")
        logger.info(f"❌ Checks Failed: {self.checks_failed}/{total}")
        logger.info(f"⚠️  Warnings: {len(self.warnings)}")
        
        if self.checks_failed > 0:
            logger.info("\n🔧 REQUIRED ACTIONS:")
            logger.info("   Review the failed checks above and run the suggested commands")
        
        if self.warnings:
            logger.info("\n⚠️  WARNINGS:")
            for warning in self.warnings:
                logger.info(f"   - {warning}")
        
        logger.info("\n" + "="*60)
        
        if self.checks_failed == 0:
            logger.info("🎉 Phase 3 verification PASSED!")
            logger.info("   Next: docker compose up -d --build")
            return 0
        else:
            logger.error("❌ Phase 3 verification FAILED")
            logger.error("   Fix the issues above before deploying")
            return 1


async def main():
    """Run all verification checks."""
    logger.info("="*60)
    logger.info("🚀 Phase 3 Verification Script")
    logger.info("="*60)
    
    verifier = Phase3Verifier()
    
    # Run checks
    verifier.verify_files()
    verifier.verify_dependencies()
    verifier.verify_docker_services()
    verifier.verify_env_configuration()
    verifier.verify_worker_integration()
    
    # Async checks
    await verifier.verify_postgres_schema()
    await verifier.verify_clickhouse_schema()
    
    # Print summary and return exit code
    return verifier.print_summary()


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
