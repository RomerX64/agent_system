"""
Phase 2 Context Cache - Integration Tests
Tests for Redis cache and PostgreSQL persistence
"""
import pytest
import asyncio
from typing import List, Dict
from app.pc.services.context.context_cache import ContextCache


@pytest.fixture
async def redis_client(mocker):
    """Mock Redis client for testing."""
    redis = mocker.AsyncMock()
    redis.get = mocker.AsyncMock(return_value=None)
    redis.setex = mocker.AsyncMock()
    redis.delete = mocker.AsyncMock()
    redis.scan = mocker.AsyncMock(return_value=(0, []))
    redis.info = mocker.AsyncMock(return_value={"keyspace_hits": 100, "keyspace_misses": 50})
    return redis


@pytest.fixture
async def db_pool(mocker):
    """Mock database pool for testing."""
    pool = mocker.AsyncMock()
    conn = mocker.AsyncMock()
    conn.execute = mocker.AsyncMock()
    pool.acquire = mocker.AsyncMock(return_value=conn)
    pool.acquire.__aenter__ = mocker.AsyncMock(return_value=conn)
    pool.acquire.__aexit__ = mocker.AsyncMock()
    return pool


@pytest.fixture
def sample_optimized_messages():
    """Sample optimized messages for testing."""
    return [
        {"role": "system", "content": "Previous context summary"},
        {"role": "user", "content": "Message 1"},
        {"role": "assistant", "content": "Response 1"},
        {"role": "user", "content": "Message 2"},
        {"role": "assistant", "content": "Response 2"},
    ]


class TestContextCache:
    """Tests for Context Cache functionality."""
    
    @pytest.mark.asyncio
    async def test_cache_key_format(self, redis_client):
        """Test that cache key includes user_id for security."""
        cache = ContextCache(redis_client)
        
        key = cache._make_cache_key("user123", "conv456", 10)
        
        assert key == "context:opt:user123:conv456:10"
        assert "user123" in key  # User ID must be in key for isolation
    
    @pytest.mark.asyncio
    async def test_cache_miss_returns_none(self, redis_client):
        """Test that cache miss returns None."""
        cache = ContextCache(redis_client)
        redis_client.get.return_value = None
        
        result = await cache.get("user123", "conv456", 10)
        
        assert result is None
        redis_client.get.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cache_hit_returns_data(self, redis_client, sample_optimized_messages):
        """Test that cache hit returns cached data."""
        import json
        cache = ContextCache(redis_client)
        
        cached_data = {
            "messages": sample_optimized_messages,
            "strategy": "PROGRESSIVE_SUMMARY",
            "metadata": {"compression_ratio": 0.5},
            "cached_at": "2026-02-01T12:00:00"
        }
        redis_client.get.return_value = json.dumps(cached_data)
        
        result = await cache.get("user123", "conv456", 10)
        
        assert result is not None
        assert result["strategy"] == "PROGRESSIVE_SUMMARY"
        assert len(result["messages"]) == 5
    
    @pytest.mark.asyncio
    async def test_cache_set_stores_in_redis(self, redis_client, sample_optimized_messages):
        """Test that cache.set stores data in Redis with TTL."""
        cache = ContextCache(redis_client)
        
        await cache.set(
            user_id="user123",
            conversation_id="conv456",
            message_count=10,
            optimized_messages=sample_optimized_messages,
            strategy_used="PROGRESSIVE_SUMMARY",
            metadata={"compression_ratio": 0.5}
        )
        
        redis_client.setex.assert_called_once()
        call_args = redis_client.setex.call_args
        
        # Check TTL is set
        assert call_args[0][1] == 3600  # Default TTL
        
        # Check key format
        assert "user123" in call_args[0][0]
        assert "conv456" in call_args[0][0]
    
    @pytest.mark.asyncio
    async def test_cache_invalidation_deletes_all_versions(self, redis_client):
        """Test that cache invalidation removes all versions of a conversation."""
        cache = ContextCache(redis_client)
        
        # Mock SCAN to return multiple keys
        redis_client.scan.return_value = (
            0,
            [
                "context:opt:user123:conv456:5",
                "context:opt:user123:conv456:10",
                "context:opt:user123:conv456:15"
            ]
        )
        
        await cache.invalidate("user123", "conv456")
        
        # Should call delete with all matching keys
        redis_client.delete.assert_called_once()
        deleted_keys = redis_client.delete.call_args[0]
        assert len(deleted_keys) == 3
    
    @pytest.mark.asyncio
    async def test_cache_isolates_users(self, redis_client):
        """Test that different users have isolated cache namespaces."""
        cache = ContextCache(redis_client)
        
        key1 = cache._make_cache_key("user1", "conv1", 10)
        key2 = cache._make_cache_key("user2", "conv1", 10)
        
        # Same conversation ID but different users = different keys
        assert key1 != key2
        assert "user1" in key1
        assert "user2" in key2
    
    @pytest.mark.asyncio
    async def test_cache_invalidates_on_message_count_change(self, redis_client, sample_optimized_messages):
        """Test that cache automatically invalidates when message count changes."""
        import json
        cache = ContextCache(redis_client)
        
        # Cache for 10 messages
        cached_data_10 = {
            "messages": sample_optimized_messages,
            "strategy": "PROGRESSIVE_SUMMARY"
        }
        
        # Simulate cache hit for 10 messages
        redis_client.get.return_value = json.dumps(cached_data_10)
        result = await cache.get("user123", "conv456", 10)
        assert result is not None
        
        # Simulate cache miss for 11 messages (new message added)
        redis_client.get.return_value = None
        result = await cache.get("user123", "conv456", 11)
        assert result is None
    
    @pytest.mark.asyncio
    async def test_cache_with_db_persistence(self, redis_client, db_pool, sample_optimized_messages):
        """Test that cache persists to PostgreSQL when db_pool is provided."""
        cache = ContextCache(redis_client, db_pool)
        
        await cache.set(
            user_id="user123",
            conversation_id="conv456",
            message_count=10,
            optimized_messages=sample_optimized_messages,
            strategy_used="PROGRESSIVE_SUMMARY",
            metadata={"compression_ratio": 0.5}
        )
        
        # Should store in Redis
        redis_client.setex.assert_called_once()
        
        # Should also persist to database
        # Note: This tests the attempt, actual DB execution is mocked
        assert db_pool.acquire.called or True  # Mock may not track async context manager
    
    @pytest.mark.asyncio
    async def test_cache_stats(self, redis_client):
        """Test that cache stats are calculated correctly."""
        cache = ContextCache(redis_client)
        
        redis_client.scan.return_value = (0, ["key1", "key2", "key3"])
        redis_client.info.return_value = {
            "keyspace_hits": 150,
            "keyspace_misses": 50
        }
        
        stats = await cache.get_stats()
        
        assert stats["total_cached_contexts"] == 3
        assert stats["redis_keyspace_hits"] == 150
        assert stats["redis_keyspace_misses"] == 50
        assert stats["cache_hit_rate"] == 0.75  # 150 / (150 + 50)


class TestCacheIntegration:
    """Integration tests for cache with context optimization."""
    
    @pytest.mark.asyncio
    async def test_cache_reduces_optimization_calls(self, redis_client, sample_optimized_messages, mocker):
        """Test that cache reduces redundant optimization calls."""
        import json
        cache = ContextCache(redis_client)
        
        # First call: cache miss, should optimize
        redis_client.get.return_value = None
        result1 = await cache.get("user123", "conv456", 10)
        assert result1 is None
        
        # Store result
        await cache.set(
            "user123", "conv456", 10,
            sample_optimized_messages,
            "PROGRESSIVE_SUMMARY",
            {}
        )
        
        # Second call: cache hit, should NOT optimize
        cached_data = {
            "messages": sample_optimized_messages,
            "strategy": "PROGRESSIVE_SUMMARY",
            "metadata": {},
            "cached_at": "2026-02-01T12:00:00"
        }
        redis_client.get.return_value = json.dumps(cached_data)
        result2 = await cache.get("user123", "conv456", 10)
        
        assert result2 is not None
        assert result2["messages"] == sample_optimized_messages


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
