from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple
from app.pc.services.context.token_counter import TokenCounter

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

# Factory / Manager
class ContextManager:
    def __init__(self):
        self.counter = TokenCounter()
        self.strategies = {
            "full": FullContextStrategy(),
            "window": SlidingWindowStrategy(self.counter),
            # "progressive": ProgressiveSummaryStrategy(), # To be implemented with Summarizer Worker integration
            # "aggressive": AggressiveSummaryStrategy(),   # To be implemented with Summarizer Worker integration
        }
        
    def optimization_strategy(self, messages: List[Dict[str, str]], limits: Dict[str, int]) -> Tuple[List[Dict[str, str]], str]:
        """
        Selects and applies the best strategy based on current token count.
        """
        total_tokens = self.counter.count_messages(messages)
        
        # Simple Logic based on limits from .env
        limit_full = limits.get("full", 4000)
        limit_max = limits.get("max", 128000)
        
        if total_tokens < limit_full:
            return self.strategies["full"].apply(messages, limit_full)
        else:
            # Fallback to window for now until Summarizer is fully active
            return self.strategies["window"].apply(messages, limit_max)
