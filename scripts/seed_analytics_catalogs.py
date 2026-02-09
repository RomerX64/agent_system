"""
Seed script for analytics catalog tables.
Creates initial UserIntent and ConversationDomain entries.

Usage:
    python scripts/seed_analytics_catalogs.py
"""
import asyncio
import logging
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select

from app.pc.infrastructure.config import settings
from app.client.rdb.models import UserIntent, ConversationDomain

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =============================================================================
# SEED DATA
# =============================================================================

USER_INTENTS = [
    # Informational
    {"name": "search_info", "category": "informational", "description": "User looking for information or answers"},
    {"name": "explain_concept", "category": "informational", "description": "User wants explanation of a concept"},
    {"name": "compare_options", "category": "informational", "description": "User comparing alternatives"},
    {"name": "get_recommendation", "category": "informational", "description": "User seeking recommendations"},

    # Transactional
    {"name": "make_reservation", "category": "transactional", "description": "User wants to book/reserve something"},
    {"name": "place_order", "category": "transactional", "description": "User wants to order a product/service"},
    {"name": "cancel_booking", "category": "transactional", "description": "User wants to cancel a reservation"},
    {"name": "modify_booking", "category": "transactional", "description": "User wants to change a reservation"},
    {"name": "check_status", "category": "transactional", "description": "User checking order/booking status"},

    # Support
    {"name": "report_problem", "category": "support", "description": "User reporting an issue"},
    {"name": "ask_help", "category": "support", "description": "User needs assistance"},
    {"name": "give_feedback", "category": "support", "description": "User providing feedback"},
    {"name": "complaint", "category": "support", "description": "User making a complaint"},

    # Creative
    {"name": "code_request", "category": "creative", "description": "User wants code generation"},
    {"name": "content_creation", "category": "creative", "description": "User wants text/content creation"},
    {"name": "brainstorm", "category": "creative", "description": "User wants ideas/brainstorming"},
    {"name": "analysis", "category": "creative", "description": "User wants data/content analysis"},

    # Social
    {"name": "greeting", "category": "social", "description": "User greeting or casual talk"},
    {"name": "goodbye", "category": "social", "description": "User ending conversation"},
    {"name": "small_talk", "category": "social", "description": "Casual conversation"},

    # Other
    {"name": "unclear", "category": "other", "description": "Intent could not be determined"},
    {"name": "off_topic", "category": "other", "description": "User message not related to system purpose"},
]

CONVERSATION_DOMAINS = [
    {"name": "technology", "description": "Technology, software, hardware topics"},
    {"name": "business", "description": "Business, commerce, entrepreneurship"},
    {"name": "hospitality", "description": "Restaurants, hotels, reservations"},
    {"name": "education", "description": "Learning, training, academic"},
    {"name": "health", "description": "Health, wellness, medical"},
    {"name": "finance", "description": "Banking, payments, investments"},
    {"name": "entertainment", "description": "Movies, music, games"},
    {"name": "travel", "description": "Travel, tourism, transportation"},
    {"name": "legal", "description": "Legal matters, contracts"},
    {"name": "general", "description": "General purpose conversation"},
    {"name": "unknown", "description": "Domain could not be determined"},
]


async def seed_catalogs():
    """Seed the analytics catalog tables."""
    logger.info("🌱 Starting analytics catalogs seed...")

    # Create async engine
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        try:
            # Seed UserIntents
            logger.info("Seeding UserIntent catalog...")
            for intent_data in USER_INTENTS:
                # Check if exists
                result = await session.execute(
                    select(UserIntent).where(UserIntent.name == intent_data["name"])
                )
                existing = result.scalar_one_or_none()

                if not existing:
                    intent = UserIntent(**intent_data)
                    session.add(intent)
                    logger.info(f"  + Added intent: {intent_data['name']}")
                else:
                    logger.info(f"  - Skipped (exists): {intent_data['name']}")

            # Seed ConversationDomains
            logger.info("Seeding ConversationDomain catalog...")
            for domain_data in CONVERSATION_DOMAINS:
                result = await session.execute(
                    select(ConversationDomain).where(ConversationDomain.name == domain_data["name"])
                )
                existing = result.scalar_one_or_none()

                if not existing:
                    domain = ConversationDomain(**domain_data)
                    session.add(domain)
                    logger.info(f"  + Added domain: {domain_data['name']}")
                else:
                    logger.info(f"  - Skipped (exists): {domain_data['name']}")

            await session.commit()

            # Count records
            intent_count = (await session.execute(select(UserIntent))).scalars().all()
            domain_count = (await session.execute(select(ConversationDomain))).scalars().all()

            logger.info(f"\n✅ Seeding complete!")
            logger.info(f"   UserIntents: {len(intent_count)}")
            logger.info(f"   ConversationDomains: {len(domain_count)}")

        except Exception as e:
            logger.error(f"❌ Seeding failed: {e}")
            await session.rollback()
            raise
        finally:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_catalogs())
