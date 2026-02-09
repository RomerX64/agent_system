"""
Add archived columns to PostgreSQL tables for ETL Phase 3.

This migration adds two columns to tables that will be archived:
- archived: BOOLEAN (default FALSE)
- archived_at: TIMESTAMP (nullable)

Tables modified:
- messages
- conversations
- events
- conversation_summaries

Usage:
    python scripts/add_archived_columns.py
"""

import asyncio
import logging
from sqlalchemy import text
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from dotenv import load_dotenv

# Load environment
load_dotenv(".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


TABLES = ["messages", "conversations", "events", "conversation_summaries"]


async def add_archived_columns():
    """Add archived columns to all ETL tables."""
    logger.info("🔧 Adding archived columns to PostgreSQL tables...")
    
    db_manager = DatabaseManager(settings.DATABASE_URL)
    
    try:
        async with db_manager.session_factory() as session:
            for table in TABLES:
                logger.info(f"  Processing table: {table}")
                
                # Check if columns already exist
                check_query = text(f"""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = '{table}' 
                    AND column_name IN ('archived', 'archived_at')
                """)
                
                result = await session.execute(check_query)
                existing_columns = {row[0] for row in result.fetchall()}
                
                # Add archived column if not exists
                if 'archived' not in existing_columns:
                    add_archived = text(f"""
                        ALTER TABLE {table}
                        ADD COLUMN archived BOOLEAN DEFAULT FALSE
                    """)
                    await session.execute(add_archived)
                    logger.info(f"    ✅ Added 'archived' column to {table}")
                else:
                    logger.info(f"    ℹ️  Column 'archived' already exists in {table}")
                
                # Add archived_at column if not exists
                if 'archived_at' not in existing_columns:
                    add_archived_at = text(f"""
                        ALTER TABLE {table}
                        ADD COLUMN archived_at TIMESTAMP NULL
                    """)
                    await session.execute(add_archived_at)
                    logger.info(f"    ✅ Added 'archived_at' column to {table}")
                else:
                    logger.info(f"    ℹ️  Column 'archived_at' already exists in {table}")
                
                # Create index on archived for faster queries
                index_name = f"idx_{table}_archived"
                create_index = text(f"""
                    CREATE INDEX IF NOT EXISTS {index_name}
                    ON {table} (archived, archived_at)
                """)
                await session.execute(create_index)
                logger.info(f"    ✅ Created index {index_name}")
            
            await session.commit()
            logger.info("✅ All columns added successfully")
            
    except Exception as e:
        logger.error(f"❌ Error adding columns: {e}", exc_info=True)
        raise
    
    finally:
        await db_manager.close()


async def verify_columns():
    """Verify that all columns were added correctly."""
    logger.info("🔍 Verifying columns...")
    
    db_manager = DatabaseManager(settings.DATABASE_URL)
    
    try:
        async with db_manager.session_factory() as session:
            for table in TABLES:
                query = text(f"""
                    SELECT column_name, data_type, is_nullable, column_default
                    FROM information_schema.columns
                    WHERE table_name = '{table}'
                    AND column_name IN ('archived', 'archived_at')
                    ORDER BY column_name
                """)
                
                result = await session.execute(query)
                columns = result.fetchall()
                
                logger.info(f"  {table}:")
                for col in columns:
                    logger.info(f"    - {col[0]} ({col[1]}) nullable={col[2]} default={col[3]}")
            
            logger.info("✅ Verification complete")
            
    finally:
        await db_manager.close()


async def main():
    """Main entry point."""
    logger.info("🚀 Starting PostgreSQL schema migration for Phase 3")
    
    await add_archived_columns()
    await verify_columns()
    
    logger.info("✅ Migration complete!")
    logger.info("   Next steps:")
    logger.info("   1. Run: python scripts/setup_clickhouse_etl.py")
    logger.info("   2. Configure .env.phase3 with your settings")
    logger.info("   3. Restart workers to activate ETL pipeline")


if __name__ == "__main__":
    asyncio.run(main())
