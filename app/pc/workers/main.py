import asyncio
import logging
from bullmq import Worker
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def process_job(job, token):
    logger.info(f"Processing job {job.id} with data: {job.data}")
    # Example processing logic
    await asyncio.sleep(1)
    logger.info(f"Job {job.id} completed")
    return {"status": "completed", "result": "success"}

async def main():
    redis_opts = {
        "host": settings.REDIS_HOST,
        "port": settings.REDIS_PORT,
        "password": settings.REDIS_PASSWORD,
        "db": 0
    }
    
    worker = Worker("message-queue", process_job, {"connection": redis_opts})
    
    logger.info("Worker started, listening for jobs on 'message-queue'...")
    
    # Keep the worker running
    # In a real scenario, you might want more robust signal handling
    while True:
        await asyncio.sleep(1)

if __name__ == "__main__":
    asyncio.run(main())
