"""
Products REST API Router.
CRUD + semantic search via Qdrant + vectorization enqueue.
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from app.pc.services.security.rate_limiter import get_rate_limit
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService
from app.pc.services.queue.producer import get_queue_pool
from app.client.rdb.models import Product
from app.pc.api.v1.products.schemas import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse,
    ProductSearchQuery,
    ProductSearchResponse,
    ProductSearchResult,
)
from arq.connections import ArqRedis
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/products", tags=["Products"], dependencies=[Depends(get_rate_limit(times=30, seconds=60))])

_db = DatabaseManager(settings.DATABASE_URL)


async def _get_session():
    async with _db.session_factory() as session:
        yield session


# =============================================================================
# CREATE
# =============================================================================

@router.post("/", response_model=ProductResponse, status_code=201)
async def create_product(
    data: ProductCreate,
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """Create a new product and enqueue vectorization."""
    # Check SKU uniqueness
    if data.sku:
        exists = await session.execute(select(Product).where(Product.sku == data.sku))
        if exists.scalars().first():
            raise HTTPException(409, f"Product with SKU '{data.sku}' already exists.")

    product = Product(**data.model_dump())
    session.add(product)
    await session.commit()
    await session.refresh(product)

    # Enqueue vectorization
    await queue.enqueue_job("vectorize_product", product.id)
    await logger.info("product.created", product_id=product.id, name=product.name)

    return ProductResponse.model_validate(product)


# =============================================================================
# LIST
# =============================================================================

@router.get("/", response_model=ProductListResponse)
async def list_products(
    category: Optional[str] = None,
    active_only: bool = True,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(_get_session),
):
    """List products with filters and pagination."""
    stmt = select(Product)
    count_stmt = select(func.count(Product.id))

    if active_only:
        stmt = stmt.where(Product.is_active == True)
        count_stmt = count_stmt.where(Product.is_active == True)
    if category:
        stmt = stmt.where(Product.category == category)
        count_stmt = count_stmt.where(Product.category == category)

    total_result = await session.execute(count_stmt)
    total = total_result.scalar() or 0

    stmt = stmt.order_by(Product.created_at.desc())
    stmt = stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(stmt)
    items = result.scalars().all()

    return ProductListResponse(
        items=[ProductResponse.model_validate(p) for p in items],
        total=total,
        page=page,
        per_page=per_page,
    )


# =============================================================================
# GET BY ID
# =============================================================================

@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: int,
    session: AsyncSession = Depends(_get_session),
):
    """Get product details."""
    stmt = select(Product).where(Product.id == product_id)
    result = await session.execute(stmt)
    product = result.scalars().first()

    if not product:
        raise HTTPException(404, "Product not found.")

    return ProductResponse.model_validate(product)


# =============================================================================
# UPDATE
# =============================================================================

@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    data: ProductUpdate,
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """Update a product. Re-vectorizes if description or name changes."""
    stmt = select(Product).where(Product.id == product_id)
    result = await session.execute(stmt)
    product = result.scalars().first()

    if not product:
        raise HTTPException(404, "Product not found.")

    update_data = data.model_dump(exclude_unset=True)
    needs_revectorize = "name" in update_data or "description" in update_data

    for key, value in update_data.items():
        setattr(product, key, value)

    await session.commit()
    await session.refresh(product)

    # Re-vectorize if content changed
    if needs_revectorize:
        product.vectorized = False
        await session.commit()
        await queue.enqueue_job("vectorize_product", product.id)

    await logger.info("product.updated", product_id=product.id)

    return ProductResponse.model_validate(product)


# =============================================================================
# DELETE (soft)
# =============================================================================

@router.delete("/{product_id}", response_model=ProductResponse)
async def deactivate_product(
    product_id: int,
    session: AsyncSession = Depends(_get_session),
):
    """Deactivate a product (soft delete)."""
    stmt = select(Product).where(Product.id == product_id)
    result = await session.execute(stmt)
    product = result.scalars().first()

    if not product:
        raise HTTPException(404, "Product not found.")

    product.is_active = False
    await session.commit()
    await session.refresh(product)

    await logger.info("product.deactivated", product_id=product.id)

    return ProductResponse.model_validate(product)


# =============================================================================
# SEMANTIC SEARCH (via Qdrant)
# =============================================================================

@router.post("/search", response_model=ProductSearchResponse, dependencies=[Depends(get_rate_limit(times=15, seconds=60))])
async def search_products(
    query: ProductSearchQuery,
    session: AsyncSession = Depends(_get_session),
):
    """Search products using semantic similarity via Qdrant."""
    try:
        from app.pc.services.providers.embedding_provider import get_embeddings_with_fallback

        embeddings = get_embeddings_with_fallback()
        query_vector = await embeddings.aembed_query(query.query)

        vector_service = VectorDbService(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        results = vector_service.search_vectors(
            collection_name="products",
            query_vector=query_vector,
            limit=query.limit,
            score_threshold=0.5,
        )

        search_results = []
        for hit in results:
            product_id = hit.payload.get("product_id")
            if product_id:
                stmt = select(Product).where(Product.id == product_id, Product.is_active == True)

                # Apply price filters
                if query.min_price is not None:
                    stmt = stmt.where(Product.price >= query.min_price)
                if query.max_price is not None:
                    stmt = stmt.where(Product.price <= query.max_price)
                if query.category:
                    stmt = stmt.where(Product.category == query.category)

                result = await session.execute(stmt)
                product = result.scalars().first()
                if product:
                    search_results.append(ProductSearchResult(
                        product=ProductResponse.model_validate(product),
                        relevance_score=round(hit.score, 4),
                    ))

        return ProductSearchResponse(
            query=query.query,
            results=search_results,
            total=len(search_results),
        )

    except Exception as e:
        await logger.error("product.search_failed", error=str(e))
        raise HTTPException(500, f"Search failed: {str(e)}")
