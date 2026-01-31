import logging
from typing import Any, Dict, Optional
from bullmq import Queue, Worker, Job
from redis.asyncio import Redis

logger = logging.getLogger(__name__)

class QueueService:
    """
    Service for managing BullMQ queues.
    Abstracts adding jobs and configuring workers.
    """
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self.redis_connection = Redis.from_url(redis_url, decode_responses=True)
        self.queues: Dict[str, Queue] = {}

    async def get_queue(self, queue_name: str) -> Queue:
        """Get or create a queue instance."""
        if queue_name not in self.queues:
            self.queues[queue_name] = Queue(
                queue_name, 
                {"connection": self.redis_connection}
            )
        return self.queues[queue_name]

    async def add_job(
        self, 
        queue_name: str, 
        job_name: str, 
        data: Dict[str, Any], 
        opts: Optional[Dict[str, Any]] = None
    ) -> Job:
        """Add a job to a specific queue."""
        try:
            queue = await self.get_queue(queue_name)
            job = await queue.add(job_name, data, opts or {})
            logger.info(f"Job {job.id} added to {queue_name}")
            return job
        except Exception as e:
            logger.error(f"Failed to add job to {queue_name}: {e}")
            raise

    async def add_repeatable_job(
        self,
        queue_name: str,
        job_name: str,
        data: Dict[str, Any],
        cron: str,
        opts: Optional[Dict[str, Any]] = None
    ) -> Job:
        """Add a repeatable job (Cron) to a queue."""
        try:
            queue = await self.get_queue(queue_name)
            opts = opts or {}
            opts["repeat"] = {"pattern": cron}
            job = await queue.add(job_name, data, opts)
            logger.info(f"Repeatable Job {job_name} added to {queue_name} with cron {cron}")
            return job
        except Exception as e:
            logger.error(f"Failed to add repeatable job to {queue_name}: {e}")
            raise

    async def close(self):
        """Close all queue connections."""
        for queue in self.queues.values():
            await queue.close()
        await self.redis_connection.close()

# Note: Worker implementation is usually separate as it runs in a different process.
# This service is primarily for Producers (adding jobs).
