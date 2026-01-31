import logging
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

logger = logging.getLogger(__name__)

class VectorDbService:
    """
    Service for interacting with Qdrant Vector Database.
    """
    def __init__(self, host: str, port: int = 6333):
        self.client = QdrantClient(host=host, port=port)
    
    def ensure_collection(self, collection_name: str, vector_size: int = 1536):
        """Create collection if it doesn't exist."""
        try:
            collections = self.client.get_collections()
            exists = any(c.name == collection_name for c in collections.collections)
            
            if not exists:
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
                logger.info(f"Created collection: {collection_name}")
        except Exception as e:
            logger.error(f"Error ensuring collection {collection_name}: {e}")
            raise

    def upsert_vectors(self, collection_name: str, points: List[PointStruct]):
        """Upsert vectors into a collection."""
        try:
            self.client.upsert(
                collection_name=collection_name,
                points=points
            )
        except Exception as e:
            logger.error(f"Error upserting vectors to {collection_name}: {e}")
            raise

    def search_vectors(
        self, 
        collection_name: str, 
        query_vector: List[float], 
        limit: int = 5,
        score_threshold: Optional[float] = None
    ) -> List[Any]:
        """Search for similar vectors."""
        try:
            results = self.client.search(
                collection_name=collection_name,
                query_vector=query_vector,
                limit=limit,
                score_threshold=score_threshold
            )
            return results
        except Exception as e:
            logger.error(f"Error searching vectors in {collection_name}: {e}")
            return []

    def close(self):
        """No explicit close needed for sync client, but good practice for interface."""
        pass
