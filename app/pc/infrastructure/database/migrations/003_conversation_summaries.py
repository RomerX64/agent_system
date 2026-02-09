"""
Database migration for conversation_summaries table - Phase 2
Stores long-term summaries for auditing and reuse
"""

CREATE_CONVERSATION_SUMMARIES_TABLE = """
CREATE TABLE IF NOT EXISTS conversation_summaries (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    conversation_id VARCHAR(255) NOT NULL UNIQUE,
    summary_text TEXT,
    strategy VARCHAR(50) NOT NULL,
    compression_ratio FLOAT,
    style VARCHAR(50) DEFAULT 'conversational',
    token_count_original INTEGER,
    token_count_optimized INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_conversation_id (conversation_id),
    INDEX idx_strategy (strategy),
    INDEX idx_created_at (created_at)
);

-- Trigger to update updated_at
CREATE OR REPLACE FUNCTION update_conversation_summaries_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER conversation_summaries_updated_at
    BEFORE UPDATE ON conversation_summaries
    FOR EACH ROW
    EXECUTE FUNCTION update_conversation_summaries_updated_at();

-- Comment
COMMENT ON TABLE conversation_summaries IS 'Stores optimized context summaries for Phase 2 Context Intelligence';
COMMENT ON COLUMN conversation_summaries.strategy IS 'FULL_CONTEXT, PROGRESSIVE_SUMMARY, AGGRESSIVE_SUMMARY, or SLIDING_WINDOW';
COMMENT ON COLUMN conversation_summaries.compression_ratio IS 'Target compression ratio (0.5 for progressive, 0.7 for aggressive)';
"""

DROP_CONVERSATION_SUMMARIES_TABLE = """
DROP TRIGGER IF EXISTS conversation_summaries_updated_at ON conversation_summaries;
DROP FUNCTION IF EXISTS update_conversation_summaries_updated_at();
DROP TABLE IF EXISTS conversation_summaries;
"""


async def apply_migration(db_pool):
    """Apply the migration to create conversation_summaries table."""
    async with db_pool.acquire() as conn:
        await conn.execute(CREATE_CONVERSATION_SUMMARIES_TABLE)
    print("✅ Migration applied: conversation_summaries table created")


async def rollback_migration(db_pool):
    """Rollback the migration."""
    async with db_pool.acquire() as conn:
        await conn.execute(DROP_CONVERSATION_SUMMARIES_TABLE)
    print("✅ Migration rolled back: conversation_summaries table dropped")


if __name__ == "__main__":
    import asyncio
    import asyncpg
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    async def run():
        db_pool = await asyncpg.create_pool(os.getenv("DATABASE_URL"))
        
        try:
            await apply_migration(db_pool)
        finally:
            await db_pool.close()
    
    asyncio.run(run())
