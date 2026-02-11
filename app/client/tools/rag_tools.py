"""
RAG Tools - Tools for Retrieval Augmented Generation using Qdrant.
These tools enable the RAG agent to search through knowledge bases.
"""
import logging
from typing import Any, Optional, List, Dict
from pydantic import BaseModel, Field

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService

logger = logging.getLogger(__name__)


class SearchKnowledgeBaseInput(BaseModel):
    """Input schema for knowledge base search."""
    query: str = Field(..., description="The search query to find relevant information")
    collection: str = Field(
        default="knowledge_base",
        description="The collection to search in (default: knowledge_base)"
    )
    limit: int = Field(
        default=5,
        description="Maximum number of results to return"
    )


class SearchKnowledgeBase:
    """
    Tool for searching the knowledge base using RAG.
    Uses Qdrant for vector similarity search.
    """
    name: str = "search_knowledge_base"
    description: str = (
        "Search the knowledge base for relevant information. "
        "Use this tool when you need to find specific information to answer a question. "
        "Returns the most relevant documents based on semantic similarity."
    )

    def __init__(self, embedding_model: Optional[Any] = None):
        """
        Initialize the search tool.

        Args:
            embedding_model: Optional embedding model. If not provided,
                           will use OpenAI embeddings.
        """
        self._vector_service: Optional[VectorDbService] = None
        self._embedding_model = embedding_model
        self._initialized = False

    async def _ensure_initialized(self):
        """Lazy initialization of vector service."""
        if self._initialized:
            return

        try:
            qdrant_host = getattr(settings, 'QDRANT_HOST', 'localhost')
            qdrant_port = int(getattr(settings, 'QDRANT_PORT', 6333))
            self._vector_service = VectorDbService(host=qdrant_host, port=qdrant_port)
            self._initialized = True
        except Exception as e:
            logger.warning(f"Failed to initialize vector service: {e}")
            self._initialized = True

    async def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for the query text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        try:
            # Use centralized embedding provider with fallback
            from app.pc.services.providers.embedding_provider import get_embeddings_with_fallback

            if self._embedding_model is None:
                self._embedding_model = get_embeddings_with_fallback()

            embedding = await self._embedding_model.aembed_query(text)
            return embedding

        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise

    async def execute(
        self,
        query: str,
        collection: str = "knowledge_base",
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Execute the knowledge base search.

        Args:
            query: Search query
            collection: Collection name to search
            limit: Max results

        Returns:
            Dict with search results
        """
        await self._ensure_initialized()

        if not self._vector_service:
            return {
                "success": False,
                "error": "Vector service not available",
                "results": []
            }

        try:
            # Generate query embedding
            query_embedding = await self._get_embedding(query)

            # Search in Qdrant
            results = self._vector_service.search_vectors(
                collection_name=collection,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=0.7  # Only return relevant results
            )

            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "content": result.payload.get("content", ""),
                    "title": result.payload.get("title", ""),
                    "source": result.payload.get("source", ""),
                    "score": result.score,
                    "metadata": result.payload.get("metadata", {})
                })

            logger.info(f"🔍 RAG search for '{query[:50]}...' returned {len(formatted_results)} results")

            return {
                "success": True,
                "query": query,
                "results": formatted_results,
                "total": len(formatted_results)
            }

        except Exception as e:
            logger.error(f"RAG search failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "results": []
            }
