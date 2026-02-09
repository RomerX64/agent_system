"""
Phase 2 Context Intelligence - Unit Tests
Tests for Progressive/Aggressive strategies and multi-style summarization
"""
import pytest
import asyncio
from typing import List, Dict
from app.pc.services.context.strategies import (
    ContextManager,
    ProgressiveSummaryStrategy,
    AggressiveSummaryStrategy,
    FullContextStrategy,
    SlidingWindowStrategy
)
from app.pc.services.context.token_counter import TokenCounter


@pytest.fixture
def token_counter():
    """Fixture for token counter."""
    return TokenCounter()


@pytest.fixture
def sample_messages():
    """Generate sample conversation messages."""
    return [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": f"This is message number {i}. " * 10}
        for i in range(50)
    ]


@pytest.fixture
def context_manager():
    """Fixture for context manager."""
    return ContextManager()


class TestFullContextStrategy:
    """Tests for Full Context strategy (< 4K tokens)."""
    
    def test_full_context_returns_all_messages(self, sample_messages):
        """Test that full context returns all messages unchanged."""
        strategy = FullContextStrategy()
        optimized, strategy_name = strategy.apply(sample_messages[:5], token_limit=4000)
        
        assert len(optimized) == 5
        assert optimized == sample_messages[:5]
        assert strategy_name == "FULL_CONTEXT"


class TestSlidingWindowStrategy:
    """Tests for Sliding Window strategy (> 16K tokens)."""
    
    def test_sliding_window_keeps_recent_messages(self, sample_messages, token_counter):
        """Test that sliding window keeps only recent messages that fit."""
        strategy = SlidingWindowStrategy(token_counter)
        
        # With 1000 token limit, should keep only a few recent messages
        optimized, strategy_name = strategy.apply(sample_messages, token_limit=1000)
        
        assert len(optimized) < len(sample_messages)
        assert strategy_name == "SLIDING_WINDOW"
        # Should include system message
        assert optimized[0]["role"] == "system"
    
    def test_sliding_window_respects_token_limit(self, sample_messages, token_counter):
        """Test that sliding window respects token limit."""
        strategy = SlidingWindowStrategy(token_counter)
        token_limit = 2000
        
        optimized, _ = strategy.apply(sample_messages, token_limit=token_limit)
        
        # Count tokens in optimized messages
        total_tokens = token_counter.count_messages(optimized)
        assert total_tokens <= token_limit


class TestProgressiveSummaryStrategy:
    """Tests for Progressive Summary strategy (4-8K tokens)."""
    
    @pytest.mark.asyncio
    async def test_progressive_keeps_last_10_messages(self, sample_messages, token_counter):
        """Test that progressive strategy keeps last 10 messages."""
        strategy = ProgressiveSummaryStrategy(token_counter, summarizer=False)
        
        optimized, strategy_name = await strategy.apply_async(
            sample_messages,
            token_limit=6000,
            style="conversational"
        )
        
        assert strategy_name == "PROGRESSIVE_SUMMARY"
        # Should have summary message + 10 recent messages
        assert len(optimized) <= 11
        # Last 10 should be unchanged
        assert optimized[-10:] == sample_messages[-10:]
    
    @pytest.mark.asyncio
    async def test_progressive_creates_summary_message(self, sample_messages, token_counter):
        """Test that progressive strategy creates a summary message."""
        strategy = ProgressiveSummaryStrategy(token_counter, summarizer=False)
        
        optimized, _ = await strategy.apply_async(
            sample_messages,
            token_limit=6000
        )
        
        # First message should be the summary
        assert optimized[0]["role"] == "system"
        assert "metadata" in optimized[0]
        assert optimized[0]["metadata"]["type"] == "progressive_summary"
        assert optimized[0]["metadata"]["compression_ratio"] == 0.5


class TestAggressiveSummaryStrategy:
    """Tests for Aggressive Summary strategy (8-16K tokens)."""
    
    @pytest.mark.asyncio
    async def test_aggressive_keeps_last_5_messages(self, sample_messages, token_counter):
        """Test that aggressive strategy keeps last 5 messages."""
        strategy = AggressiveSummaryStrategy(token_counter, summarizer=False)
        
        optimized, strategy_name = await strategy.apply_async(
            sample_messages,
            token_limit=12000,
            style="executive"
        )
        
        assert strategy_name == "AGGRESSIVE_SUMMARY"
        # Should have summary message + 5 recent messages
        assert len(optimized) <= 6
        # Last 5 should be unchanged
        assert optimized[-5:] == sample_messages[-5:]
    
    @pytest.mark.asyncio
    async def test_aggressive_has_higher_compression(self, sample_messages, token_counter):
        """Test that aggressive strategy has 70% compression ratio."""
        strategy = AggressiveSummaryStrategy(token_counter, summarizer=False)
        
        optimized, _ = await strategy.apply_async(
            sample_messages,
            token_limit=12000
        )
        
        # Check metadata
        assert optimized[0]["metadata"]["compression_ratio"] == 0.7


class TestContextManager:
    """Tests for Context Manager orchestration."""
    
    def test_context_manager_initializes_all_strategies(self, context_manager):
        """Test that context manager initializes all 4 strategies."""
        assert "full" in context_manager.strategies
        assert "window" in context_manager.strategies
        assert "progressive" in context_manager.strategies
        assert "aggressive" in context_manager.strategies
    
    @pytest.mark.asyncio
    async def test_selects_full_context_for_small_conversations(self, context_manager):
        """Test that context manager selects full context for < 4K tokens."""
        messages = [
            {"role": "user", "content": "Short message"} for _ in range(5)
        ]
        
        limits = {"full": 4000, "progressive": 8000, "aggressive": 16000, "max": 128000}
        optimized, strategy = await context_manager.optimization_strategy_async(messages, limits)
        
        assert strategy == "FULL_CONTEXT"
        assert len(optimized) == len(messages)
    
    @pytest.mark.asyncio
    async def test_selects_progressive_for_medium_conversations(self, context_manager, sample_messages):
        """Test that context manager selects progressive for 4-8K tokens."""
        # Use enough messages to hit 4-8K range
        messages = sample_messages[:20]
        
        limits = {"full": 100, "progressive": 8000, "aggressive": 16000, "max": 128000}
        optimized, strategy = await context_manager.optimization_strategy_async(messages, limits)
        
        assert strategy == "PROGRESSIVE_SUMMARY"
    
    @pytest.mark.asyncio
    async def test_selects_aggressive_for_large_conversations(self, context_manager, sample_messages):
        """Test that context manager selects aggressive for 8-16K tokens."""
        # Use enough messages to hit 8-16K range
        messages = sample_messages[:40]
        
        limits = {"full": 100, "progressive": 200, "aggressive": 16000, "max": 128000}
        optimized, strategy = await context_manager.optimization_strategy_async(messages, limits)
        
        assert strategy == "AGGRESSIVE_SUMMARY"
    
    @pytest.mark.asyncio
    async def test_selects_sliding_window_for_very_large_conversations(self, context_manager, sample_messages):
        """Test that context manager selects sliding window for > 16K tokens."""
        messages = sample_messages * 2  # Very large conversation
        
        limits = {"full": 100, "progressive": 200, "aggressive": 300, "max": 128000}
        optimized, strategy = await context_manager.optimization_strategy_async(messages, limits)
        
        assert strategy == "SLIDING_WINDOW"


@pytest.mark.asyncio
async def test_optimization_flow_end_to_end(context_manager, sample_messages):
    """Test complete optimization flow with different message counts."""
    limits = {"full": 4000, "progressive": 8000, "aggressive": 16000, "max": 128000}
    
    # Test with 3 messages (should use full context)
    small_conv = sample_messages[:3]
    optimized, strategy = await context_manager.optimization_strategy_async(small_conv, limits)
    assert strategy == "FULL_CONTEXT"
    assert len(optimized) == 3
    
    # Test with 20 messages (should use progressive)
    medium_conv = sample_messages[:20]
    optimized, strategy = await context_manager.optimization_strategy_async(medium_conv, limits)
    assert strategy == "PROGRESSIVE_SUMMARY"
    
    # Test with 40 messages (should use aggressive)
    large_conv = sample_messages[:40]
    optimized, strategy = await context_manager.optimization_strategy_async(large_conv, limits)
    assert strategy == "AGGRESSIVE_SUMMARY"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
