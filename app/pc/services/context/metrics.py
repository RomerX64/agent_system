"""
Context Optimization Metrics - Phase 2
Prometheus metrics for context optimization and summarization quality
"""
import os
import logging
from typing import Optional
from prometheus_client import Counter, Histogram, Gauge
import openai

logger = logging.getLogger(__name__)

# Environment configuration
ENABLE_COHERENCE_SCORING = os.getenv("ENABLE_COHERENCE_SCORING", "true").lower() == "true"
MAX_TOKENS_PER_SUMMARY = int(os.getenv("MAX_TOKENS_PER_SUMMARY", "2000"))
MAX_SUMMARIES_PER_MINUTE = int(os.getenv("MAX_SUMMARIES_PER_MINUTE", "50"))

# Context Optimization Metrics
context_optimization_duration = Histogram(
    "context_optimization_duration_seconds",
    "Time taken to optimize context",
    ["strategy"]
)

context_token_reduction = Gauge(
    "context_token_reduction_ratio",
    "Token reduction ratio achieved by optimization",
    ["strategy"]
)

context_cache_hits = Counter(
    "context_cache_hits_total",
    "Number of context cache hits",
    ["hit_type"]  # hit, miss
)

context_optimization_errors = Counter(
    "context_optimization_errors_total",
    "Number of context optimization errors",
    ["strategy", "error_type"]
)

# Summarization Metrics
summarization_duration = Histogram(
    "summarization_duration_seconds",
    "Time taken to generate summary",
    ["style", "provider"]
)

summarization_tokens_used = Counter(
    "summarization_tokens_used_total",
    "Total tokens consumed for summarization",
    ["style", "provider", "token_type"]  # prompt, completion
)

summarization_cost = Counter(
    "summarization_cost_usd_total",
    "Estimated cost of summarization in USD",
    ["style", "provider"]
)

summary_coherence_score = Gauge(
    "summary_coherence_score",
    "LLM-evaluated coherence score (0-10)",
    ["style"]
)

summarization_errors = Counter(
    "summarization_errors_total",
    "Number of summarization errors",
    ["provider", "error_type"]
)

# Rate Limiting Metrics
summarization_rate_limit_exceeded = Counter(
    "summarization_rate_limit_exceeded_total",
    "Number of times rate limit was exceeded"
)

summarization_token_limit_exceeded = Counter(
    "summarization_token_limit_exceeded_total",
    "Number of times token limit was exceeded"
)


class CoherenceEvaluator:
    """
    Evaluates summary coherence using LLM self-evaluation.
    """
    
    def __init__(self):
        self.openai_client = None
        if os.getenv("OPENAI_API_KEY"):
            self.openai_client = openai.AsyncOpenAI(
                api_key=os.getenv("OPENAI_API_KEY"),
                organization=os.getenv("OPENAI_ORG_ID")
            )
    
    async def evaluate(self, original_text: str, summary_text: str, style: str) -> Optional[float]:
        """
        Evaluate summary coherence on a scale of 0-10.
        
        Args:
            original_text: Original conversation text
            summary_text: Generated summary
            style: Summarization style used
        
        Returns:
            Score from 0-10, or None if evaluation fails
        """
        if not ENABLE_COHERENCE_SCORING or not self.openai_client:
            return None
        
        try:
            evaluation_prompt = f"""
Rate the following summary on a scale of 0-10 based on these criteria:
- Accuracy: Does it capture key information?
- Coherence: Is it well-structured and clear?
- Style adherence: Does it match the "{style}" style?
- Completeness: Does it cover important points?

Original text (first 500 chars):
{original_text[:500]}...

Summary:
{summary_text}

Respond with ONLY a number from 0-10, no explanation.
"""
            
            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a summary quality evaluator. Respond only with a number 0-10."},
                    {"role": "user", "content": evaluation_prompt}
                ],
                temperature=0.1,
                max_tokens=10
            )
            
            score_text = response.choices[0].message.content.strip()
            score = float(score_text)
            
            # Clamp to 0-10
            score = max(0.0, min(10.0, score))
            
            # Update metric
            summary_coherence_score.labels(style=style).set(score)
            
            logger.info(f"Coherence score for {style} summary: {score}/10")
            return score
            
        except Exception as e:
            logger.error(f"Failed to evaluate coherence: {e}")
            return None


# Rate Limiter for Summarization
class SummarizationRateLimiter:
    """
    Simple in-memory rate limiter for summarization calls.
    Uses token bucket algorithm.
    """
    
    def __init__(self):
        from collections import deque
        from time import time
        self.calls = deque()
        self.max_calls = MAX_SUMMARIES_PER_MINUTE
        self.window = 60  # 60 seconds
    
    def is_allowed(self) -> bool:
        """Check if a new summarization call is allowed."""
        from time import time
        now = time()
        
        # Remove calls outside the window
        while self.calls and self.calls[0] < now - self.window:
            self.calls.popleft()
        
        # Check if we're under the limit
        if len(self.calls) < self.max_calls:
            self.calls.append(now)
            return True
        else:
            summarization_rate_limit_exceeded.inc()
            return False
    
    def get_current_rate(self) -> int:
        """Get current number of calls in the window."""
        from time import time
        now = time()
        
        # Clean old calls
        while self.calls and self.calls[0] < now - self.window:
            self.calls.popleft()
        
        return len(self.calls)


def check_token_limit(text: str, max_tokens: int = MAX_TOKENS_PER_SUMMARY) -> bool:
    """
    Check if text is within token limit for summarization.
    
    Args:
        text: Text to check
        max_tokens: Maximum allowed tokens
    
    Returns:
        True if within limit, False otherwise
    """
    try:
        import tiktoken
        encoding = tiktoken.encoding_for_model("gpt-4")
        token_count = len(encoding.encode(text))
        
        if token_count > max_tokens:
            summarization_token_limit_exceeded.inc()
            logger.warning(f"Text exceeds token limit: {token_count} > {max_tokens}")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Failed to check token limit: {e}")
        return True  # Allow on error


def estimate_cost(tokens_used: int, provider: str, token_type: str = "prompt") -> float:
    """
    Estimate cost of summarization in USD.
    
    Pricing (as of 2026):
    - GPT-4o-mini: $0.150 / 1M prompt tokens, $0.600 / 1M completion tokens
    - Gemini 1.5 Flash: $0.075 / 1M prompt tokens, $0.300 / 1M completion tokens
    """
    pricing = {
        "openai": {
            "prompt": 0.150 / 1_000_000,
            "completion": 0.600 / 1_000_000
        },
        "gemini": {
            "prompt": 0.075 / 1_000_000,
            "completion": 0.300 / 1_000_000
        }
    }
    
    rate = pricing.get(provider, {}).get(token_type, 0)
    return tokens_used * rate


# Global instances
coherence_evaluator = CoherenceEvaluator()
rate_limiter = SummarizationRateLimiter()
