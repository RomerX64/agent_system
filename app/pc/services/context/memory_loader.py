"""
Memory Loader - Loads conversation history from PostgreSQL and Redis cache.
Part of the Context Engineering layer for agent context management.
"""
import logging
import json
from typing import List, Dict, Optional, Any
from datetime import datetime

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.cache import CacheService

logger = logging.getLogger(__name__)

# Cache TTL for conversation history (5 minutes)
HISTORY_CACHE_TTL = 300


class MemoryLoader:
    """
    Service responsible for loading conversation context from
    Hot Storage (Redis) and Cold Storage (Postgres).

    Flow:
    1. Try Redis cache first (fast path)
    2. On cache miss, load from PostgreSQL
    3. Cache result in Redis for subsequent calls
    """

    def __init__(
        self,
        db_manager: Optional[DatabaseManager] = None,
        cache_service: Optional[CacheService] = None
    ):
        """
        Initialize with optional injected dependencies.
        If not provided, will initialize from settings on first use.
        """
        self._db_manager = db_manager
        self._cache_service = cache_service
        self._initialized = False

    async def _ensure_initialized(self):
        """Lazy initialization of database and cache connections."""
        if self._initialized:
            return

        try:
            if self._db_manager is None:
                database_url = getattr(settings, 'DATABASE_URL', None)
                if database_url:
                    self._db_manager = DatabaseManager(database_url)

            if self._cache_service is None:
                redis_url = getattr(settings, 'REDIS_URL', None)
                if redis_url:
                    self._cache_service = CacheService(redis_url)

            self._initialized = True
        except Exception as e:
            logger.warning(f"MemoryLoader initialization partial: {e}")
            self._initialized = True

    async def load_context(
        self,
        conversation_id: str,
        limit: int = 50
    ) -> List[Dict[str, str]]:
        """
        Loads the conversation history for context injection.

        Args:
            conversation_id: Unique identifier for the conversation
            limit: Maximum number of messages to retrieve

        Returns:
            List of message dicts in format: [{"role": "user", "content": "..."}, ...]
        """
        await self._ensure_initialized()

        cache_key = f"history:{conversation_id}:{limit}"

        # 1. Try Redis cache first
        if self._cache_service:
            try:
                cached = await self._cache_service.get(cache_key, namespace="context")
                if cached:
                    logger.debug(f"✅ Cache HIT for conversation {conversation_id}")
                    return cached
                logger.debug(f"❌ Cache MISS for conversation {conversation_id}")
            except Exception as e:
                logger.warning(f"Cache read error: {e}")

        # 2. Load from PostgreSQL
        messages = await self._load_from_db(conversation_id, limit)

        # 3. Cache result if we have cache service
        if self._cache_service and messages:
            try:
                await self._cache_service.set(
                    cache_key,
                    messages,
                    ttl=HISTORY_CACHE_TTL,
                    namespace="context"
                )
                logger.debug(f"💾 Cached {len(messages)} messages for {conversation_id}")
            except Exception as e:
                logger.warning(f"Cache write error: {e}")

        return messages

    async def _load_from_db(
        self,
        conversation_id: str,
        limit: int
    ) -> List[Dict[str, str]]:
        """
        Load messages from PostgreSQL database.

        Args:
            conversation_id: Conversation ID to load
            limit: Max messages to retrieve

        Returns:
            List of formatted messages
        """
        if not self._db_manager:
            logger.debug("No database manager available, returning empty history")
            return []

        try:
            # Import here to avoid circular imports
            from app.client.rdb.models import Message

            async with self._db_manager.session_factory() as session:
                # Query messages for this conversation, ordered by creation time
                query = (
                    select(Message)
                    .where(Message.conversation_id == conversation_id)
                    .where(Message.archived == False)
                    .order_by(desc(Message.created_at))
                    .limit(limit)
                )

                result = await session.execute(query)
                db_messages = result.scalars().all()

                # Reverse to get chronological order and format
                messages = [
                    {
                        "role": msg.role,
                        "content": msg.content
                    }
                    for msg in reversed(db_messages)
                ]

                logger.info(f"📚 Loaded {len(messages)} messages from DB for {conversation_id}")
                return messages

        except Exception as e:
            logger.error(f"Database load error for {conversation_id}: {e}")
            return []

    async def load_summary(self, conversation_id: str) -> Optional[str]:
        """
        Loads the latest summary for long-term memory.

        Args:
            conversation_id: Conversation to get summary for

        Returns:
            Summary text or None if not available
        """
        await self._ensure_initialized()

        # Try cache first
        if self._cache_service:
            try:
                cached = await self._cache_service.get(
                    f"summary:{conversation_id}",
                    namespace="context"
                )
                if cached:
                    return cached
            except Exception as e:
                logger.warning(f"Cache read error for summary: {e}")

        # TODO: Load from conversation_summaries table when implemented
        return None

    async def save_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        message_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Save a message to the database and invalidate cache.

        Args:
            conversation_id: Conversation this message belongs to
            role: Message role (user, assistant, system)
            content: Message content
            message_id: Optional custom message ID
            metadata: Optional metadata dict

        Returns:
            True if saved successfully
        """
        await self._ensure_initialized()

        if not self._db_manager:
            logger.warning("No database manager, cannot save message")
            return False

        try:
            from app.client.rdb.models import Message
            import uuid

            async with self._db_manager.session_factory() as session:
                msg = Message(
                    id=message_id or str(uuid.uuid4()),
                    conversation_id=conversation_id,
                    role=role,
                    content=content,
                    metadata=metadata or {}
                )
                session.add(msg)
                await session.commit()

                # Invalidate cache for this conversation
                if self._cache_service:
                    await self._cache_service.delete(
                        f"history:{conversation_id}:50",
                        namespace="context"
                    )

                logger.info(f"💾 Saved message to conversation {conversation_id}")
                return True

        except Exception as e:
            logger.error(f"Failed to save message: {e}")
            return False


# Singleton instance
_memory_loader: Optional[MemoryLoader] = None


def get_memory_loader() -> MemoryLoader:
    """Get or create the global MemoryLoader instance."""
    global _memory_loader
    if _memory_loader is None:
        _memory_loader = MemoryLoader()
    return _memory_loader
