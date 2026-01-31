from arq.connections import RedisSettings
from app.pc.services.queue.connection import get_redis_settings
from app.pc.services.queue.definitions import QueueName

# This file will be the entrypoint for the ARQ worker process.
# Usage: arq app.pc.services.queue.settings.WorkerSettings

class WorkerSettings:
    """
    ARQ Worker Configuration.
    """
    
    # Connection settings
    redis_settings: RedisSettings = get_redis_settings()
    
    # Queues to listen to (unfortunately ARQ listens to one queue per worker instance by default 
    # unless using custom job retrieval, but we can spawn multiple workers or use standard queue for most)
    # Ideally, we separate workers by priority. For this setup, we'll start with listening to STANDARD.
    # To listen to multiple, we might need multiple worker processes or a custom implementation.
    # For simplicity in V1: all tasks go to one queue or we run 3 worker commands.
    queue_name = QueueName.STANDARD
    
    # Concurrency controls
    max_jobs = 20
    
    # Tasks will be imported here to avoid circular imports during definition
    from app.pc.workers.summarizer import summarize_context
    functions = [summarize_context] 
    
    # Periodic tasks (Cron)
    cron_jobs = []

    # Startup/Shutdown hooks
    async def on_startup(self, ctx):
        print("🚀 Worker Starting Up...")
        # Initialize DB connections, Context loaders, etc.

    async def on_shutdown(self, ctx):
        print("🛑 Worker Shutting Down...")
