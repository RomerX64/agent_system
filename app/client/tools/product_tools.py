"""
Tools for the Purchase Agent — product search, details, stock, and ordering.
"""
import logging
from typing import Any, Optional, Dict, List
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService
from app.client.rdb.models import Product, Order, OrderItem
from core.abstraction.interfaces import ITool

logger = logging.getLogger(__name__)

# Lazy DB access
_session_factory = None


def _get_session_factory():
    global _session_factory
    if _session_factory is None:
        engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


class SearchProducts(ITool):
    """Search products using semantic similarity via Qdrant."""
    name = "search_products"
    description = (
        "Search for products using natural language. "
        "Returns the most relevant products based on the query. "
        "Use this when the user asks about products, items, or wants to browse."
    )

    def __init__(self):
        self._embeddings = None
        self._vector_service = None

    async def execute(self, query: str, limit: int = 5) -> str:
        try:
            from app.pc.services.providers.embedding_provider import get_embeddings_with_fallback

            if not self._embeddings:
                self._embeddings = get_embeddings_with_fallback()
            if not self._vector_service:
                self._vector_service = VectorDbService(
                    host=settings.QDRANT_HOST, port=settings.QDRANT_PORT
                )

            query_vector = await self._embeddings.aembed_query(query)
            results = self._vector_service.search_vectors(
                collection_name="products",
                query_vector=query_vector,
                limit=limit,
                score_threshold=0.5,
            )

            if not results:
                return "No products found matching your search."

            lines = [f"Found {len(results)} product(s):"]
            for hit in results:
                p = hit.payload
                lines.append(
                    f"- **{p.get('name', 'N/A')}** (ID: {p.get('product_id')}) "
                    f"— ${p.get('price', 0):.2f} | Stock: {p.get('stock', 0)} "
                    f"| {p.get('description', '')[:80]}"
                )
            return "\n".join(lines)

        except Exception as e:
            logger.error(f"Product search failed: {e}")
            return f"Error searching products: {str(e)}"


class GetProductDetails(ITool):
    """Get detailed information about a specific product."""
    name = "get_product_details"
    description = "Get full details of a product by its ID. Use when the user wants more info about a specific product."

    async def execute(self, product_id: int) -> str:
        session_factory = _get_session_factory()
        async with session_factory() as session:
            stmt = select(Product).where(Product.id == product_id)
            result = await session.execute(stmt)
            product = result.scalars().first()

            if not product:
                return f"Product with ID {product_id} not found."

            return (
                f"**{product.name}** (ID: {product.id})\n"
                f"Description: {product.description}\n"
                f"Price: ${product.price:.2f}\n"
                f"Stock: {product.stock} units\n"
                f"Category: {product.category or 'N/A'}\n"
                f"SKU: {product.sku or 'N/A'}\n"
                f"Status: {'Active' if product.is_active else 'Inactive'}"
            )


class CheckStock(ITool):
    """Check stock availability for a product."""
    name = "check_stock"
    description = "Check if a product is in stock and how many units are available."

    async def execute(self, product_id: int, quantity: int = 1) -> str:
        session_factory = _get_session_factory()
        async with session_factory() as session:
            stmt = select(Product).where(Product.id == product_id, Product.is_active == True)
            result = await session.execute(stmt)
            product = result.scalars().first()

            if not product:
                return f"Product ID {product_id} not found or inactive."

            if product.stock >= quantity:
                return f"✅ '{product.name}' is in stock. Available: {product.stock} units. Requested: {quantity}."
            else:
                return f"❌ Insufficient stock for '{product.name}'. Available: {product.stock}, Requested: {quantity}."


class CreateOrder(ITool):
    """Create a purchase order for products."""
    name = "create_order"
    description = (
        "Create an order for one or more products. "
        "Requires customer name, contact, and a list of product IDs with quantities. "
        "Format items as: 'product_id:quantity' separated by commas (e.g., '1:2,3:1')."
    )

    async def execute(self, customer_name: str, customer_contact: str, items_str: str) -> str:
        """
        Args:
            customer_name: Customer name
            customer_contact: Phone or email
            items_str: Comma-separated 'product_id:quantity' pairs
        """
        session_factory = _get_session_factory()
        async with session_factory() as session:
            # Parse items
            try:
                item_pairs = [
                    (int(p.split(":")[0]), int(p.split(":")[1]))
                    for p in items_str.split(",")
                ]
            except (ValueError, IndexError):
                return "Error: Invalid format. Use 'product_id:quantity' separated by commas (e.g., '1:2,3:1')."

            # Validate stock and build items
            order_items = []
            total = 0.0

            for product_id, quantity in item_pairs:
                stmt = select(Product).where(Product.id == product_id, Product.is_active == True)
                result = await session.execute(stmt)
                product = result.scalars().first()

                if not product:
                    return f"Error: Product ID {product_id} not found or inactive."
                if product.stock < quantity:
                    return f"Error: Insufficient stock for '{product.name}'. Available: {product.stock}, Requested: {quantity}."

                # Decrease stock
                product.stock -= quantity
                item_total = product.price * quantity
                total += item_total

                order_items.append(OrderItem(
                    product_id=product.id,
                    quantity=quantity,
                    unit_price=product.price,
                ))

            # Create order
            order = Order(
                customer_name=customer_name,
                customer_contact=customer_contact,
                total=total,
                status="CONFIRMED",
            )
            session.add(order)
            await session.flush()  # Get order.id

            for item in order_items:
                item.order_id = order.id
                session.add(item)

            await session.commit()

            lines = [
                f"✅ Order #{order.id} created successfully!",
                f"Customer: {customer_name} ({customer_contact})",
                f"Total: ${total:.2f}",
                f"Items:",
            ]
            for pid, qty in item_pairs:
                lines.append(f"  - Product #{pid} × {qty}")

            return "\n".join(lines)
