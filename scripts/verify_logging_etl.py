import asyncio
import sys
import os
import logging
import structlog

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.logging_config import setup_logging
from app.pc.workers.etl import EtlWorker

async def main():
    print("🚀 Starting Logging & ETL Verification...")
    
    # 1. Verify Logging
    print("\n[1] Testing Structured Logging...")
    setup_logging()
    logger = structlog.get_logger()
    logger.info("verification_test", message="This should be invalid JSON if not configured, but valid JSON if working.")
    print("✅ Check output above for JSON format.")

    # 2. Verify ETL Worker Logic
    print("\n[2] Testing ETL Worker Logic...")
    worker = EtlWorker()
    try:
        await worker.process_etl_sync({})
        print("✅ ETL Worker logic executed without error")
    except Exception as e:
        print(f"❌ ETL Worker error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
