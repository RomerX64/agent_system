import os
import logging
from typing import Dict, Any

import openai
from google.generativeai import GenerativeModel
import google.generativeai as genai

from app.pc.services.queue.definitions import TaskName

# Logger configuration
logger = logging.getLogger(__name__)

# Environment Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_ORG_ID = os.getenv("OPENAI_ORG_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

SUMMARIZER_MODEL_ID = os.getenv("SUMMARIZER_MODEL_ID", "gpt-4o-mini")
FALLBACK_MODEL_ID = os.getenv("FALLBACK_MODEL_ID", "gemini-1.5-flash")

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


async def summarize_context(ctx: Dict[str, Any], conversation_id: str, text_to_summarize: str) -> str:
    """
    Task to summarize a conversation segment.
    implements Fallback Strategy: OpenAI -> Gemini.
    """
    logger.info(f"Starting summarization for conversation {conversation_id}")
    
    summary = None
    
    # 1. Try Primary Provider (OpenAI)
    try:
        summary = await _summarize_openai(text_to_summarize)
    except Exception as e:
        logger.error(f"Primary Provider (OpenAI) failed: {e}")
        # 2. Try Fallback Provider (Gemini)
        try:
            logger.info("Attempting fallback to Gemini...")
            summary = await _summarize_gemini(text_to_summarize)
        except Exception as fallback_e:
            logger.error(f"Fallback Provider (Gemini) failed: {fallback_e}")
            # Reraise exception to let Queue retry (or move to DLQ eventually)
            raise fallback_e

    if summary:
        logger.info(f"Summarization successful for {conversation_id}")
        # TODO: Save summary to Database (Long-Term Memory)
        # await db.save_summary(conversation_id, summary)
        return summary
    
    raise Exception("Summarization returned empty result.")


async def _summarize_openai(text: str) -> str:
    if not openai_client:
        raise ValueError("OpenAI Client not initialized")
        
    response = await openai_client.chat.completions.create(
        model=SUMMARIZER_MODEL_ID,
        messages=[
            {"role": "system", "content": "You are a helpful assistant that summarizes conversation history efficiently."},
            {"role": "user", "content": f"Summarize the following conversation segment concisely:\n\n{text}"}
        ],
        temperature=0.3
    )
    return response.choices[0].message.content


async def _summarize_gemini(text: str) -> str:
    model = GenerativeModel(FALLBACK_MODEL_ID)
    
    # Gemini python client is synchronous by default or has async methods? 
    # The google-generativeai lib >0.3.2 supports async generation
    response = await model.generate_content_async(
        f"Summarize the following conversation segment concisely:\n\n{text}"
    )
    return response.text
