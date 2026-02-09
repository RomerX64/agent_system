from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple
import logging
from app.pc.services.context.token_counter import TokenCounter

logger = logging.getLogger(__name__)

# Strategy Interface
class ContextStrategy(ABC):
    @abstractmethod
    def apply(self, messages: List[Dict[str, str]], token_limit: int) -> Tuple[List[Dict[str, str]], str]:
        """
        Returns: (Optimized Messages, Strategy Name Used)
        """
        pass

# Context Strategies
class FullContextStrategy(ContextStrategy):
    def apply(self, messages: List[Dict[str, str]], token_limit: int) -> Tuple[List[Dict[str, str]], str]:
        return messages, "FULL_CONTEXT"

class SlidingWindowStrategy(ContextStrategy):
    """
    Keeps the system prompt + last N messages that fit in the limit.
    """
    def __init__(self, counter: TokenCounter):
        self.counter = counter

    def apply(self, messages: List[Dict[str, str]], token_limit: int) -> Tuple[List[Dict[str, str]], str]:
        if not messages:
            return [], "SLIDING_WINDOW"
            
        system_prompt = [m for m in messages if m["role"] == "system"]
        chat_history = [m for m in messages if m["role"] != "system"]
        
        current_tokens = self.counter.count_messages(system_prompt)
        selected_history = []
        
        # Add messages from newest to oldest
        for msg in reversed(chat_history):
            msg_tokens = self.counter.count_messages([msg])
            if current_tokens + msg_tokens <= token_limit:
                selected_history.insert(0, msg)
                current_tokens += msg_tokens
            else:
                break
                
        return system_prompt + selected_history, "SLIDING_WINDOW"


class ProgressiveSummaryStrategy(ContextStrategy):
    """
    For 4-8K token conversations.
    Keeps last 10 messages verbatim, summarizes older ones.
    Compression ratio: 50%
    """
    def __init__(self, counter: TokenCounter, summarizer=None):
        self.counter = counter
        self.summarizer = summarizer
        
    async def apply_async(self, messages: List[Dict[str, str]], token_limit: int, style: str = "conversational") -> Tuple[List[Dict[str, str]], str]:
        """Async version that performs summarization."""
        if not messages:
            return [], "PROGRESSIVE_SUMMARY"
            
        # Keep last 10 messages
        recent_messages = messages[-10:]
        older_messages = messages[:-10]
        
        if not older_messages:
            return messages, "PROGRESSIVE_SUMMARY"
        
        # Convert older messages to text
        messages_text = "\n".join([
            f"{msg.get('role', 'unknown')}: {msg.get('content', '')}" 
            for msg in older_messages
        ])
        
        # Summarize older messages with summarizer worker
        logger.info(f"Progressive summary: {len(older_messages)} messages to summarize")
        
        if self.summarizer:
            try:
                from app.pc.workers.summarizer import summarize_context
                summary_text = await summarize_context(
                    ctx={}, 
                    conversation_id="context_optimization",
                    text_to_summarize=messages_text,
                    style=style,
                    max_tokens=500  # Target 500 tokens for 50% compression
                )
            except Exception as e:
                logger.error(f"Summarization failed: {e}, falling back to truncation")
                summary_text = f"Context: {len(older_messages)} previous messages"
        else:
            summary_text = f"Context: {len(older_messages)} previous messages"
        
        # Create context message
        context_message = {
            "role": "system",
            "content": f"Previous conversation context:\n{summary_text}",
            "metadata": {
                "type": "progressive_summary",
                "original_message_count": len(older_messages),
                "compression_ratio": 0.5,
                "style": style
            }
        }
        
        return [context_message] + recent_messages, "PROGRESSIVE_SUMMARY"
    
    def apply(self, messages: List[Dict[str, str]], token_limit: int) -> Tuple[List[Dict[str, str]], str]:
        """Sync version for compatibility - returns messages without summarization."""
        logger.warning("ProgressiveSummaryStrategy.apply() called synchronously - use apply_async() for full functionality")
        return messages[-10:], "PROGRESSIVE_SUMMARY"


class AggressiveSummaryStrategy(ContextStrategy):
    """
    For 8-16K token conversations.
    Keeps last 5 messages, aggressively summarizes rest (70% compression).
    """
    def __init__(self, counter: TokenCounter, summarizer=None):
        self.counter = counter
        self.summarizer = summarizer
        
    async def apply_async(self, messages: List[Dict[str, str]], token_limit: int, style: str = "executive") -> Tuple[List[Dict[str, str]], str]:
        """Async version that performs summarization."""
        if not messages:
            return [], "AGGRESSIVE_SUMMARY"
            
        # Keep last 5 messages
        recent_messages = messages[-5:]
        older_messages = messages[:-5]
        
        if not older_messages:
            return messages, "AGGRESSIVE_SUMMARY"
        
        # Convert older messages to text
        messages_text = "\n".join([
            f"{msg.get('role', 'unknown')}: {msg.get('content', '')}" 
            for msg in older_messages
        ])
        
        # Aggressively summarize older messages
        logger.info(f"Aggressive summary: {len(older_messages)} messages (70% compression)")
        
        if self.summarizer:
            try:
                from app.pc.workers.summarizer import summarize_context
                summary_text = await summarize_context(
                    ctx={},
                    conversation_id="context_optimization",
                    text_to_summarize=messages_text,
                    style=style,
                    max_tokens=300  # Target 300 tokens for 70% compression
                )
            except Exception as e:
                logger.error(f"Summarization failed: {e}, falling back to truncation")
                summary_text = f"Brief context: {len(older_messages)} previous messages"
        else:
            summary_text = f"Brief context: {len(older_messages)} previous messages"
        
        # Create context message
        context_message = {
            "role": "system",
            "content": f"Executive summary of conversation:\n{summary_text}",
            "metadata": {
                "type": "aggressive_summary",
                "original_message_count": len(older_messages),
                "compression_ratio": 0.7,
                "style": style
            }
        }
        
        return [context_message] + recent_messages, "AGGRESSIVE_SUMMARY"
    
    def apply(self, messages: List[Dict[str, str]], token_limit: int) -> Tuple[List[Dict[str, str]], str]:
        """Sync version for compatibility - returns messages without summarization."""
        logger.warning("AggressiveSummaryStrategy.apply() called synchronously - use apply_async() for full functionality")
        return messages[-5:], "AGGRESSIVE_SUMMARY"


# Factory / Manager
class ContextManager:
    def __init__(self):
        self.counter = TokenCounter()
        self.strategies = {
            "full": FullContextStrategy(),
            "window": SlidingWindowStrategy(self.counter),
            "progressive": ProgressiveSummaryStrategy(self.counter, summarizer=True),
            "aggressive": AggressiveSummaryStrategy(self.counter, summarizer=True),
        }
        
    async def optimization_strategy_async(self, messages: List[Dict[str, str]], limits: Dict[str, int]) -> Tuple[List[Dict[str, str]], str]:
        """
        Selects and applies the best strategy based on current token count (async version).
        Supports all 4 strategies with summarization.
        """
        total_tokens = self.counter.count_messages(messages)
        
        # Token ranges from Phase 2 spec
        limit_full = limits.get("full", 4000)
        limit_progressive = limits.get("progressive", 8000)
        limit_aggressive = limits.get("aggressive", 16000)
        limit_max = limits.get("max", 128000)
        
        logger.info(f"Optimizing context: {total_tokens} tokens, selecting strategy...")
        
        if total_tokens < limit_full:
            logger.info(f"Using FULL_CONTEXT strategy ({total_tokens} < {limit_full})")
            return self.strategies["full"].apply(messages, limit_full)
        elif total_tokens < limit_progressive:
            logger.info(f"Using PROGRESSIVE_SUMMARY strategy ({limit_full} <= {total_tokens} < {limit_progressive})")
            return await self.strategies["progressive"].apply_async(messages, limit_progressive)
        elif total_tokens < limit_aggressive:
            logger.info(f"Using AGGRESSIVE_SUMMARY strategy ({limit_progressive} <= {total_tokens} < {limit_aggressive})")
            return await self.strategies["aggressive"].apply_async(messages, limit_aggressive)
        else:
            logger.info(f"Using SLIDING_WINDOW strategy ({total_tokens} >= {limit_aggressive})")
            return self.strategies["window"].apply(messages, limit_max)
        
    def optimization_strategy(self, messages: List[Dict[str, str]], limits: Dict[str, int]) -> Tuple[List[Dict[str, str]], str]:
        """
        Selects and applies the best strategy based on current token count (sync version - legacy).
        Note: Progressive and Aggressive strategies will not perform summarization in sync mode.
        """
        total_tokens = self.counter.count_messages(messages)
        
        # Simple Logic based on limits from .env
        limit_full = limits.get("full", 4000)
        limit_max = limits.get("max", 128000)
        
        if total_tokens < limit_full:
            return self.strategies["full"].apply(messages, limit_full)
        else:
            # Fallback to window for sync calls
            return self.strategies["window"].apply(messages, limit_max)
