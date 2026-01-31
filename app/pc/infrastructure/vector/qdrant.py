from qdrant_client import QdrantClient
from app.core.config import settings

qdrant_client = QdrantClient(
    host=settings.QDRANT_HOST,
    port=settings.QDRANT_PORT,
    api_key=settings.QDRANT_API_KEY
)

def get_qdrant_client():
    return qdrant_client
