import logging
import json
from typing import Optional, Any, TypeVar, Union
from redis.asyncio import Redis, ConnectionPool

logger = logging.getLogger(__name__)

T = TypeVar("T")

class CacheService:
    """
    Service for interacting with Redis cache.
    Provides methods for setting, getting, and deleting keys with namespace support.
    """
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self.pool = ConnectionPool.from_url(
            self.redis_url, 
            encoding="utf-8", 
            decode_responses=True
        )
        self.client = Redis(connection_pool=self.pool)

    async def close(self):
        """Closes the Redis connection."""
        await self.client.close()

    def _get_key(self, key: str, namespace: str = "global") -> str:
        """Helper to format keys with namespace."""
        return f"agent:{namespace}:{key}"

    async def get(self, key: str, namespace: str = "global") -> Optional[Any]:
        """Retrieve a value from cache."""
        full_key = self._get_key(key, namespace)
        try:
            value = await self.client.get(full_key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Cache get error for {full_key}: {e}")
            return None

    async def set(
        self, 
        key: str, 
        value: Any, 
        ttl: int = 3600, 
        namespace: str = "global"
    ):
        """Set a value in cache with TTL (default 1 hour)."""
        full_key = self._get_key(key, namespace)
        try:
            serialized = json.dumps(value)
            await self.client.setex(full_key, ttl, serialized)
        except Exception as e:
            logger.error(f"Cache set error for {full_key}: {e}")

    async def delete(self, key: str, namespace: str = "global"):
        """Remove a key from cache."""
        full_key = self._get_key(key, namespace)
        try:
            await self.client.delete(full_key)
        except Exception as e:
            logger.error(f"Cache delete error for {full_key}: {e}")

    async def flush_namespace(self, namespace: str):
        """Clear all keys in a specific namespace. Use with caution."""
        pattern = f"agent:{namespace}:*"
        try:
            keys = await self.client.keys(pattern)
            if keys:
                await self.client.delete(*keys)
        except Exception as e:
            logger.error(f"Cache flush namespace error for {namespace}: {e}")
