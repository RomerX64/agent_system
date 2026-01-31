import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from ..infrastructure.config import settings

# Configure logging
logger = logging.getLogger(__name__)

# Base class for SQLAlchemy models
class Base(DeclarativeBase):
    pass

class DatabaseManager:
    """
    Manages the connection to the PostgreSQL database using SQLAlchemy.
    """
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.engine = create_async_engine(
            self.database_url,
            echo=False,  # Set to True for SQL query logging
            pool_pre_ping=True,  # Check connection validity before using
            pool_size=20,
            max_overflow=10
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            autoflush=False
        )

    async def close(self):
        """Closes the database engine."""
        await self.engine.dispose()

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        Dependency for getting a database session.
        Usage: async with db_manager.get_session() as session:
        """
        async with self.session_factory() as session:
            try:
                yield session
            except Exception as e:
                logger.error(f"Database session error: {e}")
                await session.rollback()
                raise
            finally:
                await session.close()

# Global instance (initialized in main startup)
# Assuming settings is available or will be passed during app startup
# db_manager = DatabaseManager(settings.DATABASE_URL)
