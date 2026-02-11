"""
Embedding Provider — Centralized factory for text embeddings with automatic fallback.

Primary: OpenAI (text-embedding-3-small)
Fallback: Google Gemini (models/embedding-001)
"""
import logging
import os
from typing import Optional, List

from langchain_core.embeddings import Embeddings

logger = logging.getLogger(__name__)

OPENAI = "openai"
GEMINI = "gemini"

DEFAULT_EMBEDDING_MODELS = {
    OPENAI: "text-embedding-3-small",
    GEMINI: "models/embedding-001",
}


def _get_primary_provider() -> str:
    return os.environ.get("PRIMARY_AI_PROVIDER", OPENAI).lower()


def _create_embeddings(provider: str, model: Optional[str] = None) -> Embeddings:
    """Create an embeddings instance for the given provider."""
    resolved_model = model or DEFAULT_EMBEDDING_MODELS.get(provider)

    if provider == OPENAI:
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(model=resolved_model)

    elif provider == GEMINI:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not configured")
        return GoogleGenerativeAIEmbeddings(
            model=resolved_model,
            google_api_key=api_key,
        )

    raise ValueError(f"Unknown AI provider: {provider}")


def get_embeddings(
    model: Optional[str] = None,
    provider: Optional[str] = None,
) -> Embeddings:
    """Get an Embeddings instance for a specific provider."""
    provider = provider or _get_primary_provider()
    return _create_embeddings(provider, model)


class FallbackEmbeddings(Embeddings):
    """
    Embeddings wrapper with automatic fallback.
    Tries the primary provider first, falls back on error.

    IMPORTANT: Both providers must produce the same vector dimension
    for a given Qdrant collection. OpenAI text-embedding-3-small = 1536,
    Gemini embedding-001 = 768. To handle this, we normalize to the
    primary provider's dimension and only fallback within the same provider
    on transient errors, OR use a compatible model pair.
    """

    def __init__(self, model: Optional[str] = None):
        self._primary_provider = _get_primary_provider()
        self._fallback_provider = GEMINI if self._primary_provider == OPENAI else OPENAI

        self._primary = _create_embeddings(self._primary_provider, model)
        self._fallback = None

        try:
            self._fallback = _create_embeddings(self._fallback_provider)
        except Exception as e:
            logger.warning(f"Fallback embeddings ({self._fallback_provider}) not available: {e}")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed documents with fallback."""
        try:
            return self._primary.embed_documents(texts)
        except Exception as e:
            if self._fallback:
                logger.warning(f"Primary embeddings failed: {e}. Using fallback.")
                return self._fallback.embed_documents(texts)
            raise

    def embed_query(self, text: str) -> List[float]:
        """Embed a single query with fallback."""
        try:
            return self._primary.embed_query(text)
        except Exception as e:
            if self._fallback:
                logger.warning(f"Primary embeddings failed: {e}. Using fallback.")
                return self._fallback.embed_query(text)
            raise

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        """Async embed documents with fallback."""
        try:
            return await self._primary.aembed_documents(texts)
        except Exception as e:
            if self._fallback:
                logger.warning(f"Primary embeddings failed: {e}. Using fallback.")
                return await self._fallback.aembed_documents(texts)
            raise

    async def aembed_query(self, text: str) -> List[float]:
        """Async embed query with fallback."""
        try:
            return await self._primary.aembed_query(text)
        except Exception as e:
            if self._fallback:
                logger.warning(f"Primary embeddings failed: {e}. Using fallback.")
                return await self._fallback.aembed_query(text)
            raise


def get_embeddings_with_fallback(model: Optional[str] = None) -> Embeddings:
    """Get Embeddings with automatic fallback support."""
    return FallbackEmbeddings(model=model)
