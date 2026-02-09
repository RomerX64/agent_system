import os
import logging
import time
from typing import Dict, Any, Optional

import openai
from google.generativeai import GenerativeModel
import google.generativeai as genai

from app.pc.services.queue.definitions import TaskName
from app.pc.services.context.metrics import (
    summarization_duration,
    summarization_tokens_used,
    summarization_cost,
    summarization_errors,
    rate_limiter,
    check_token_limit,
    estimate_cost,
    coherence_evaluator
)

# Logger configuration
logger = logging.getLogger(__name__)

# Environment Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_ORG_ID = os.getenv("OPENAI_ORG_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

SUMMARIZER_MODEL_ID = os.getenv("SUMMARIZER_MODEL_ID", "gpt-4o-mini")
FALLBACK_MODEL_ID = os.getenv("FALLBACK_MODEL_ID", "gemini-1.5-flash")

# Multi-style prompts for Phase 2
SUMMARIZATION_STYLES = {
    "conversational": {
        "system": "You are a helpful assistant that summarizes conversation history naturally, maintaining flow and personality.",
        "user_prefix": "Summarize the following conversation naturally, keeping the conversational tone:"
    },
    "executive": {
        "system": "You are an executive assistant that creates concise bullet-point summaries.",
        "user_prefix": "Create a brief executive summary with max 5 bullet points covering key decisions and actions:"
    },
    "factual": {
        "system": "You are a factual analyst that extracts only objective facts and data.",
        "user_prefix": "Extract only the facts, data, answers, and confirmations from this conversation (no opinions):"
    },
    "technical": {
        "system": "You are a technical documentation specialist that preserves technical details.",
        "user_prefix": "Summarize this conversation preserving all numbers, dates, technical terms, and configurations:"
    }
}

# Initialize Clients
if OPENAI_API_KEY:
    openai_client = openai.AsyncOpenAI(api_key=OPENAI_API_KEY, organization=OPENAI_ORG_ID)
else:
    openai_client = None
    logger.warning("OpenAI API Key not found. Primary summarization will fail.")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    logger.warning("Gemini API Key not found. Fallback summarization will fail.")


async def summarize_context(
    ctx: Dict[str, Any], 
    conversation_id: str, 
    text_to_summarize: str,
    style: str = "conversational",
    max_tokens: Optional[int] = None
) -> str:
    """
    Task to summarize a conversation segment with multi-style support.
    Implements Fallback Strategy: OpenAI -> Gemini.
    
    Args:
        ctx: Worker context
        conversation_id: ID for tracking
        text_to_summarize: Text to summarize
        style: One of ["conversational", "executive", "factual", "technical"]
        max_tokens: Maximum tokens for summary (optional)
    """
    logger.info(f"Starting {style} summarization for conversation {conversation_id}")
    
    # Rate limiting check
    if not rate_limiter.is_allowed():
        logger.warning(f"Rate limit exceeded for summarization (current rate: {rate_limiter.get_current_rate()}/min)")
        raise Exception("Summarization rate limit exceeded. Please try again later.")
    
    # Token limit check
    if not check_token_limit(text_to_summarize):
        logger.warning(f"Text exceeds token limit for summarization")
        raise Exception("Text too long for summarization")
    
    # Validate style
    if style not in SUMMARIZATION_STYLES:
        logger.warning(f"Unknown style '{style}', falling back to 'conversational'")
        style = "conversational"
    
    summary = None
    start_time = time.time()
    provider_used = None
    
    # 1. Try Primary Provider (OpenAI)
    try:
        summary = await _summarize_openai(text_to_summarize, style, max_tokens)
        provider_used = "openai"
    except Exception as e:
        logger.error(f"Primary Provider (OpenAI) failed: {e}")
        summarization_errors.labels(provider="openai", error_type=type(e).__name__).inc()
        
        # 2. Try Fallback Provider (Gemini)
        try:
            logger.info("Attempting fallback to Gemini...")
            summary = await _summarize_gemini(text_to_summarize, style)
            provider_used = "gemini"
        except Exception as fallback_e:
            logger.error(f"Fallback Provider (Gemini) failed: {fallback_e}")
            summarization_errors.labels(provider="gemini", error_type=type(fallback_e).__name__).inc()
            # Reraise exception to let Queue retry (or move to DLQ eventually)
            raise fallback_e

    # Record duration metric
    duration = time.time() - start_time
    summarization_duration.labels(style=style, provider=provider_used).observe(duration)

    if summary:
        logger.info(f"Summarization successful for {conversation_id} (style: {style}, provider: {provider_used}, duration: {duration:.2f}s, length: {len(summary)} chars)")
        
        # Evaluate coherence (async, non-blocking)
        try:
            await coherence_evaluator.evaluate(text_to_summarize, summary, style)
        except Exception as e:
    
    # Track token usage
    import tiktoken
    encoding = tiktoken.encoding_for_model(SUMMARIZER_MODEL_ID)
    prompt_tokens = sum(len(encoding.encode(msg["content"])) for msg in messages)
        
    response = await openai_client.chat.completions.create(**params)
    
    # Record metrics
    completion_tokens = response.usage.completion_tokens if response.usage else 0
    summarization_tokens_used.labels(style=style, provider="openai", token_type="prompt").inc(prompt_tokens)
    summarization_tokens_used.labels(style=style, provider="openai", token_type="completion").inc(completion_tokens)
    
    # Estimate cost
    prompt_cost = estimate_cost(prompt_tokens, "openai", "prompt")
    completion_cost = estimate_cost(completion_tokens, "openai", "completion")
    summarization_cost.labels(style=style, provider="openai").inc(prompt_cost + completion_cost)
    
        # TODO: Save summary to Database (Long-Term Memory)
        # await db.save_summary(conversation_id, summary, style)
        return summary
    
    raise Exception("Summarization returned empty result.")


async def _summarize_openai(text: str, style: str = "conversational", max_tokens: Optional[int] = None) -> str:
    if not openai_client:
        raise ValueError("OpenAI Client not initialized")
    
    style_config = SUMMARIZATION_STYLES[style]
    
    messages = [
        {"role": "system", "content": style_config["system"]},
        {"role": "user", "content": f"{style_config['user_prefix']}\n\n{text}"}
    ]
    
    params = {
        "model": SUMMARIZER_MODEL_ID,
        "messages": messages,
      Track token usage (approximate for Gemini)
    import tiktoken
    encoding = tiktoken.encoding_for_model("gpt-4")  # Use GPT-4 tokenizer as approximation
    prompt_tokens = len(encoding.encode(prompt))
    
    # Gemini python client is synchronous by default or has async methods? 
    # The google-generativeai lib >0.3.2 supports async generation
    response = await model.generate_content_async(prompt)
    
    # Approximate completion tokens
    completion_tokens = len(encoding.encode(response.text))
    
    # Record metrics
    summarization_tokens_used.labels(style=style, provider="gemini", token_type="prompt").inc(prompt_tokens)
    summarization_tokens_used.labels(style=style, provider="gemini", token_type="completion").inc(completion_tokens)
    
    # Estimate cost
    prompt_cost = estimate_cost(prompt_tokens, "gemini", "prompt")
    completion_cost = estimate_cost(completion_tokens, "gemini", "completion")
    summarization_cost.labels(style=style, provider="gemini").inc(prompt_cost + completion_cost)
    
    if max_tokens:
        params["max_tokens"] = max_tokens
        
    response = await openai_client.chat.completions.create(**params)
    return response.choices[0].message.content


async def _summarize_gemini(text: str, style: str = "conversational") -> str:
    model = GenerativeModel(FALLBACK_MODEL_ID)
    
    style_config = SUMMARIZATION_STYLES[style]
    prompt = f"{style_config['system']}\n\n{style_config['user_prefix']}\n\n{text}"
    
    # Gemini python client is synchronous by default or has async methods? 
    # The google-generativeai lib >0.3.2 supports async generation
    response = await model.generate_content_async(prompt)
    return response.text
