import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.cache import CacheService
from app.pc.infrastructure.queue import QueueService
from app.pc.infrastructure.vector import VectorDbService
from app.pc.infrastructure.analytics import AnalyticsService

async def main():
    print("🚀 Starting Infrastructure Verification...")
    errors = []

    # 1. Postgres
    try:
        print(f"Checking Postgres at {settings.DATABASE_URL}...")
        db = DatabaseManager(settings.DATABASE_URL)
        # Just check engine connection implicitly via a ping or session
        async with db.engine.connect() as conn:
            await conn.close()
        print("✅ Postgres Connection Successful")
        await db.close()
    except Exception as e:
        print(f"❌ Postgres Failed: {e}")
        errors.append("Postgres")

    # 2. Redis
    try:
        print(f"Checking Redis at {settings.REDIS_URL}...")
        cache = CacheService(settings.REDIS_URL)
        await cache.set("verify_test", "ok", ttl=10)
        val = await cache.get("verify_test")
        if val == "ok":
            print("✅ Redis Connection & R/W Successful")
        else:
            print(f"❌ Redis Read Mismatch: {val}")
            errors.append("Redis Logic")
        await cache.close()
    except Exception as e:
        print(f"❌ Redis Failed: {e}")
        errors.append("Redis")

    # 3. Queue (BullMQ/Redis)
    try:
        print("Checking Queue Service...")
        queue = QueueService(settings.REDIS_URL)
        await queue.add_job("test-queue", "test-job", {"msg": "hello"})
        print("✅ Queue Job Added Successfully")
        await queue.close()
    except Exception as e:
        print(f"❌ Queue Failed: {e}")
        errors.append("Queue")

    # 4. Qdrant
    try:
        print(f"Checking Qdrant at {settings.QDRANT_HOST}:{settings.QDRANT_PORT}...")
        vectordb = VectorDbService(settings.QDRANT_HOST, settings.QDRANT_PORT)
        vectordb.ensure_collection("test_collection")
        print("✅ Qdrant Connection & Collection Check Successful")
    except Exception as e:
        print(f"❌ Qdrant Failed: {e}")
        errors.append("Qdrant")

    # 5. ClickHouse
    try:
        print(f"Checking ClickHouse at {settings.CLICKHOUSE_URL}...")
        analytics = AnalyticsService(settings.CLICKHOUSE_URL)
        await analytics.fetch("SELECT 1")
        print("✅ ClickHouse Connection Successful")
        await analytics.close()
    except Exception as e:
        print(f"❌ ClickHouse Failed: {e}")
        errors.append("ClickHouse")

    if errors:
        print(f"\n⚠️  Verification Finished with errors in: {', '.join(errors)}")
        sys.exit(1)
    else:
        print("\n🎉 All Infrastructure Checks Passed!")

if __name__ == "__main__":
    asyncio.run(main())
