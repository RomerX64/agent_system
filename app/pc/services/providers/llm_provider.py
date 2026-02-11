"""
LLM Provider — Centralized factory for Chat LLMs with automatic fallback.

Primary: OpenAI (ChatOpenAI)
Fallback: Google Gemini (ChatGoogleGenerativeAI)

Switchable via PRIMARY_AI_PROVIDER env var.
"""
import logging
import os
from typing import Optional, Any, List

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatResult

logger = logging.getLogger(__name__)

# Provider constants
OPENAI = "openai"
GEMINI = "gemini"

# Default models per provider
DEFAULT_MODELS = {
    OPENAI: "gpt-4o-mini",
    GEMINI: "gemini-2.0-flash",
}


def _get_primary_provider() -> str:
    return os.environ.get("PRIMARY_AI_PROVIDER", OPENAI).lower()


def _get_fallback_provider() -> str:
    primary = _get_primary_provider()
    return GEMINI if primary == OPENAI else OPENAI


def _create_llm(provider: str, model: Optional[str] = None, temperature: float = 0.3) -> BaseChatModel:
    """Create a chat LLM for the given provider."""
    resolved_model = model or DEFAULT_MODELS.get(provider, DEFAULT_MODELS[OPENAI])

    if provider == OPENAI:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=resolved_model, temperature=temperature)

    elif provider == GEMINI:
        from langchain_google_genai import ChatGoogleGenerativeAI
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not configured")
        return ChatGoogleGenerativeAI(
            model=resolved_model,
            temperature=temperature,
            google_api_key=api_key,
        )

    raise ValueError(f"Unknown AI provider: {provider}")


def get_chat_llm(
    model: Optional[str] = None,
    temperature: float = 0.3,
    provider: Optional[str] = None,
) -> BaseChatModel:
    """
    Get a Chat LLM instance for the specified (or default primary) provider.

    Args:
        model: Model name override. If None, uses the provider default.
        temperature: Sampling temperature.
        provider: Force a specific provider. If None, uses PRIMARY_AI_PROVIDER.

    Returns:
        BaseChatModel instance.
    """
    provider = provider or _get_primary_provider()
    return _create_llm(provider, model, temperature)


class FallbackChatLLM(BaseChatModel):
    """
    Chat LLM wrapper that automatically falls back from the primary provider
    to the fallback provider on errors.

    Usage:
        llm = FallbackChatLLM(model="gpt-4o-mini", temperature=0)
        result = await llm.ainvoke(messages)
    """
    primary: BaseChatModel = None
    fallback: BaseChatModel = None
    _primary_provider: str = ""
    _fallback_provider: str = ""

    class Config:
        arbitrary_types_allowed = True

    def __init__(
        self,
        model: Optional[str] = None,
        temperature: float = 0.3,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._primary_provider = _get_primary_provider()
        self._fallback_provider = _get_fallback_provider()

        self.primary = _create_llm(self._primary_provider, model, temperature)

        # Pre-build fallback (lazy would be fine too, but this ensures fail-fast config errors)
        try:
            fallback_model = DEFAULT_MODELS.get(self._fallback_provider)
            self.fallback = _create_llm(self._fallback_provider, fallback_model, temperature)
        except Exception as e:
            logger.warning(f"Fallback provider ({self._fallback_provider}) not available: {e}")
            self.fallback = None

    @property
    def _llm_type(self) -> str:
        return "fallback_chat_llm"

    def _generate(self, messages: List[BaseMessage], stop: Optional[List[str]] = None, **kwargs) -> ChatResult:
        """Synchronous generation with fallback."""
        try:
            return self.primary._generate(messages, stop=stop, **kwargs)
        except Exception as e:
            if self.fallback:
                logger.warning(f"Primary LLM ({self._primary_provider}) failed: {e}. Falling back to {self._fallback_provider}")
                return self.fallback._generate(messages, stop=stop, **kwargs)
            raise

    async def _agenerate(self, messages: List[BaseMessage], stop: Optional[List[str]] = None, **kwargs) -> ChatResult:
        """Async generation with fallback."""
        try:
            return await self.primary._agenerate(messages, stop=stop, **kwargs)
        except Exception as e:
            if self.fallback:
                logger.warning(f"Primary LLM ({self._primary_provider}) failed: {e}. Falling back to {self._fallback_provider}")
                return await self.fallback._agenerate(messages, stop=stop, **kwargs)
            raise

    def bind_functions(self, **kwargs):
        """Delegate bind_functions to primary (needed for supervisor chain)."""
        return self.primary.bind_functions(**kwargs)

    def bind_tools(self, tools, **kwargs):
        """Delegate bind_tools to primary."""
        return self.primary.bind_tools(tools, **kwargs)


def get_chat_llm_with_fallback(
    model: Optional[str] = None,
    temperature: float = 0.3,
) -> BaseChatModel:
    """
    Get a Chat LLM with automatic fallback support.

    Returns FallbackChatLLM wrapping primary + fallback providers.
    """
    return FallbackChatLLM(model=model, temperature=temperature)
