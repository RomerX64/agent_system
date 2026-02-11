"""
Product Vectorizer Worker — generates embeddings for products and upserts to Qdrant.

Jobs:
    vectorize_product(ctx, product_id) — vectorize a single product
"""
import logging
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from qdrant_client.models import PointStruct

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService
from app.client.rdb.models import Product

logger = logging.getLogger(__name__)

_session_factory = None
_vector_service = None
_embeddings = None

COLLECTION_NAME = "products"
VECTOR_SIZE = 1536  # text-embedding-3-small


def _get_session_factory():
    global _session_factory
    if _session_factory is None:
        engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


def _get_vector_service() -> VectorDbService:
    global _vector_service
    if _vector_service is None:
        _vector_service = VectorDbService(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        _vector_service.ensure_collection(COLLECTION_NAME, VECTOR_SIZE)
    return _vector_service


async def _get_embeddings():
    global _embeddings
    if _embeddings is None:
        from app.pc.services.providers.embedding_provider import get_embeddings_with_fallback
        _embeddings = get_embeddings_with_fallback()
    return _embeddings


async def vectorize_product(ctx, product_id: int):
    """
    Arq worker task — generate embedding for a product and upsert to Qdrant.
    """
    logger.info(f"🔢 Vectorizing product {product_id}...")

    session_factory = _get_session_factory()
    vector_service = _get_vector_service()
    embeddings = await _get_embeddings()

    async with session_factory() as session:
        stmt = select(Product).where(Product.id == product_id)
        result = await session.execute(stmt)
        product = result.scalars().first()

        if not product:
            logger.error(f"Product {product_id} not found for vectorization")
            return

        # Build text to embed
        text = f"{product.name}. {product.description}"
        if product.category:
            text += f" Category: {product.category}."

        try:
            # Generate embedding
            vector = await embeddings.aembed_query(text)

            # Upsert to Qdrant
            point = PointStruct(
                id=product.id,
                vector=vector,
                payload={
                    "product_id": product.id,
                    "name": product.name,
                    "description": product.description[:500],
                    "price": product.price,
                    "stock": product.stock,
                    "category": product.category,
                    "sku": product.sku,
                    "is_active": product.is_active,
                },
            )
            vector_service.upsert_vectors(COLLECTION_NAME, [point])

            # Mark as vectorized
            product.vectorized = True
            product.vectorized_at = datetime.utcnow()
            await session.commit()

            logger.info(f"✅ Product {product_id} vectorized successfully")

        except Exception as e:
            logger.error(f"❌ Vectorization failed for product {product_id}: {e}")
            raise
