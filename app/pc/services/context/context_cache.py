"""
Context Cache Layer - Phase 2
Hybrid Redis + PostgreSQL caching for optimized contexts
"""
import os
import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)

# Environment configuration
CACHE_TTL = int(os.getenv("CONTEXT_CACHE_TTL", "3600"))  # 1 hour default


class ContextCache:
    """
    Caches optimized contexts to avoid re-processing.
    Hybrid approach: Redis for speed, PostgreSQL for persistence.
    """
    
    def __init__(self, redis_client, db_pool=None):
        """
        Args:
            redis_client: Redis connection (from app.pc.infrastructure.cache)
            db_pool: PostgreSQL connection pool (optional, for async persistence)
        """
        self.redis = redis_client
        self.db_pool = db_pool
        self.ttl = CACHE_TTL
    
    def _make_cache_key(self, user_id: str, conversation_id: str, message_count: int) -> str:
        """
        Generate cache key with user_id for security isolation.
        Pattern: context:opt:{user_id}:{conversation_id}:{message_count}
        """
        return f"context:opt:{user_id}:{conversation_id}:{message_count}"
    
    async def get(
        self, 
        user_id: str, 
        conversation_id: str, 
        message_count: int
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieves cached context if available.
        Cache invalidates automatically when message_count changes.
        
        Returns:
            Dict with 'messages' and 'strategy' keys, or None if cache miss
        """
        cache_key = self._make_cache_key(user_id, conversation_id, message_count)
        
        try:
            cached = await self.redis.get(cache_key)
            
            if cached:
                logger.info(f"✅ Context cache HIT for {conversation_id} (user: {user_id}, msg_count: {message_count})")
                return json.loads(cached)
            else:
                logger.info(f"❌ Context cache MISS for {conversation_id} (user: {user_id}, msg_count: {message_count})")
                return None
        except Exception as e:
            logger.error(f"Redis cache get failed: {e}")
            return None
    
    async def set(
        self, 
        user_id: str,
        conversation_id: str, 
        message_count: int, 
        optimized_messages: List[Dict[str, str]],
        strategy_used: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Caches optimized context in Redis and optionally persists to PostgreSQL.
        
        Args:
            user_id: User identifier for security isolation
            conversation_id: Conversation identifier
            message_count: Number of messages (for cache invalidation)
            optimized_messages: The optimized message list
            strategy_used: Strategy name used (FULL_CONTEXT, PROGRESSIVE_SUMMARY, etc.)
            metadata: Additional metadata (compression_ratio, token_count, etc.)
        """
        cache_key = self._make_cache_key(user_id, conversation_id, message_count)
        
        cache_data = {
            "messages": optimized_messages,
            "strategy": strategy_used,
            "metadata": metadata or {},
            "cached_at": datetime.utcnow().isoformat()
        }
        
        try:
            # Store in Redis with TTL
            await self.redis.setex(
                cache_key,
                self.ttl,
                json.dumps(cache_data)
            )
            logger.info(f"💾 Context cached in Redis: {cache_key} (TTL: {self.ttl}s)")
            
            # Optionally persist to PostgreSQL asynchronously
            if self.db_pool:
                await self._persist_to_db(
                    user_id, 
                    conversation_id, 
                    optimized_messages, 
                    strategy_used, 
                    metadata
                )
        except Exception as e:
            logger.error(f"Failed to cache context: {e}")
    
    async def _persist_to_db(
        self,
        user_id: str,
        conversation_id: str,
        optimized_messages: List[Dict[str, str]],
        strategy_used: str,
        metadata: Optional[Dict[str, Any]]
    ):
        """
        Persist summary to PostgreSQL for long-term storage and auditing.
        Table: conversation_summaries
        """
        try:
            # Extract summary text if it's a summarized strategy
            summary_text = None
            compression_ratio = metadata.get("compression_ratio") if metadata else None
            
            if strategy_used in ["PROGRESSIVE_SUMMARY", "AGGRESSIVE_SUMMARY"]:
                # Find the summary message
                for msg in optimized_messages:
                    if msg.get("role") == "system" and "metadata" in msg:
                        summary_text = msg.get("content")
                        break
            
            async with self.db_pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO conversation_summaries 
                    (user_id, conversation_id, summary_text, strategy, compression_ratio, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    ON CONFLICT (conversation_id) 
                    DO UPDATE SET 
                        summary_text = EXCLUDED.summary_text,
                        strategy = EXCLUDED.strategy,
                        compression_ratio = EXCLUDED.compression_ratio,
                        created_at = EXCLUDED.created_at
                """, user_id, conversation_id, summary_text, strategy_used, compression_ratio, datetime.utcnow())
                
            logger.info(f"💾 Context persisted to PostgreSQL: {conversation_id}")
        except Exception as e:
            logger.error(f"Failed to persist context to DB: {e}")
            # Non-critical error, don't raise
    
    async def invalidate(self, user_id: str, conversation_id: str):
        """
        Invalidates all cached contexts for a conversation.
        Useful when conversation is deleted or reset.
        """
        # Use Redis SCAN to find all keys matching pattern
        pattern = f"context:opt:{user_id}:{conversation_id}:*"
        
        try:
            cursor = 0
            deleted_count = 0
            
            while True:
                cursor, keys = await self.redis.scan(cursor, match=pattern, count=100)
                
                if keys:
                    await self.redis.delete(*keys)
                    deleted_count += len(keys)
                
                if cursor == 0:
                    break
            
            logger.info(f"🗑️ Invalidated {deleted_count} cache entries for conversation {conversation_id}")
        except Exception as e:
            logger.error(f"Failed to invalidate cache: {e}")
    
    async def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics for monitoring.
        """
        try:
            # Count cache entries
            pattern = "context:opt:*"
            cursor = 0
            total_entries = 0
            
            while True:
                cursor, keys = await self.redis.scan(cursor, match=pattern, count=100)
                total_entries += len(keys)
                
                if cursor == 0:
                    break
            
            # Get Redis info
            info = await self.redis.info("stats")
            
            return {
                "total_cached_contexts": total_entries,
                "redis_keyspace_hits": info.get("keyspace_hits", 0),
                "redis_keyspace_misses": info.get("keyspace_misses", 0),
                "cache_hit_rate": (
                    info.get("keyspace_hits", 0) / 
                    (info.get("keyspace_hits", 0) + info.get("keyspace_misses", 1))
                ) if info.get("keyspace_hits") else 0
            }
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {"error": str(e)}
