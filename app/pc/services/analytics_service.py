import os
import logging
import json
import openai
from typing import Dict, Any, List, Optional
import google.generativeai as genai
from google.generativeai import GenerativeModel

from core.prompts.analytics import PROMPT_ANALYTICS_L1, PROMPT_ANALYTICS_L2, PROMPT_ANALYTICS_L3

logger = logging.getLogger(__name__)

# Config - Reuse same env vars for simplicity, or add specific ones
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_ORG_ID = os.getenv("OPENAI_ORG_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Models for Analytics
MODEL_L1 = "gpt-4o-mini"
MODEL_L1_FALLBACK = "gemini-1.5-flash"

MODEL_L2 = "gpt-4-turbo"
MODEL_L2_FALLBACK = "gemini-1.5-pro"

# Initialize Clients
if OPENAI_API_KEY:
    openai_client = openai.AsyncOpenAI(api_key=OPENAI_API_KEY, organization=OPENAI_ORG_ID)
else:
    openai_client = None
    logger.warning("OpenAI API Key not found. Analytics Service will be limited.")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    logger.warning("Gemini API Key not found. Analytics Fallback will fail.")

class AnalyticsService:
    """
    Service for performing L1, L2, and L3 analytics on conversations.
    """

    async def analyze_l1(self, user_id: str, duration: float, conversation_log: str) -> Dict[str, Any]:
        """
        Level 1: Rapid Classification.
        """
        prompt = PROMPT_ANALYTICS_L1.format(
            user_id=user_id,
            duration=duration,
            conversation_log=conversation_log
        )
        
        try:
            response_text = await self._call_llm(prompt, model=MODEL_L1, fallback=MODEL_L1_FALLBACK)
            return self._parse_json(response_text)
        except Exception as e:
            logger.error(f"L1 Analysis failed: {e}")
            raise

    async def analyze_l2(self, conversation_log: str) -> Dict[str, Any]:
        """
        Level 2: Deep Quality Analysis.
        """
        prompt = PROMPT_ANALYTICS_L2.format(
            conversation_log=conversation_log
        )
        
        try:
            response_text = await self._call_llm(prompt, model=MODEL_L2, fallback=MODEL_L2_FALLBACK)
            return self._parse_json(response_text)
        except Exception as e:
            logger.error(f"L2 Analysis failed: {e}")
            raise

    async def detect_patterns(self, period: str, aggregated_data: str) -> Dict[str, Any]:
        """
        Level 3: Meta-Analysis.
        """
        prompt = PROMPT_ANALYTICS_L3.format(
            period=period,
            aggregated_data=aggregated_data
        )
        
        try:
            # L3 uses the stronger model same as L2
            response_text = await self._call_llm(prompt, model=MODEL_L2, fallback=MODEL_L2_FALLBACK)
            return self._parse_json(response_text)
        except Exception as e:
            logger.error(f"L3 Analysis failed: {e}")
            raise

    async def _call_llm(self, prompt: str, model: str, fallback: str) -> str:
        """
        Executes LLM call with Fallback Strategy: OpenAI -> Gemini.
        """
        # 1. Try Primary (OpenAI)
        if openai_client:
            try:
                response = await openai_client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are a precise analytics engine. Output valid JSON only."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,
                    response_format={"type": "json_object"}
                )
                return response.choices[0].message.content
            except Exception as e:
                logger.warning(f"Primary model {model} failed: {e}. Attempting fallback...")
        
        # 2. Try Fallback (Gemini)
        if GEMINI_API_KEY:
            try:
                gemini_model = GenerativeModel(fallback)
                # Ensure JSON structure request in prompt if model doesn't support mode natively universally
                final_prompt = prompt + "\n\nIMPORTANT: Return only raw JSON without markdown formatting."
                response = await gemini_model.generate_content_async(final_prompt)
                return response.text
            except Exception as e:
                logger.error(f"Fallback model {fallback} failed: {e}")
                raise e
        
        raise Exception("No available LLM providers configured or both failed.")

    def _parse_json(self, text: str) -> Dict[str, Any]:
        """
        Safely parses JSON from LLM response.
        """
        try:
            # Clean up potential markdown formatting
            cleaned = text.replace("```json", "").replace("```", "").strip()
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {text}")
            raise e
