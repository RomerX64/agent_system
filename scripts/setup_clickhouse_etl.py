"""
Setup ClickHouse schemas for ETL pipeline.

Creates tables for archived data with partitioning, TTL, and compression.
Run this script once before starting the ETL pipeline.

Usage:
    python scripts/setup_clickhouse_etl.py
"""

import asyncio
import os
from aiochclient import ChClient
from aiohttp import ClientSession
from dotenv import load_dotenv

# Load environment variables
load_dotenv(".env.phase3")
load_dotenv(".env")

CLICKHOUSE_HOST = os.getenv("CLICKHOUSE_HOST", "localhost")
CLICKHOUSE_PORT = int(os.getenv("CLICKHOUSE_PORT", "8123"))
CLICKHOUSE_DATABASE = os.getenv("CLICKHOUSE_DATABASE", "default")
CLICKHOUSE_TTL_DAYS = int(os.getenv("CLICKHOUSE_TTL_DAYS", "365"))
CLICKHOUSE_COMPRESSION = os.getenv("CLICKHOUSE_COMPRESSION", "ZSTD")


async def create_tables():
    """Create ClickHouse tables for ETL pipeline."""
    
    async with ClientSession() as session:
        client = ChClient(session, url=f"http://{CLICKHOUSE_HOST}:{CLICKHOUSE_PORT}")
        
        print(f"🔗 Connected to ClickHouse at {CLICKHOUSE_HOST}:{CLICKHOUSE_PORT}")
        
        # Table 1: messages_log
        messages_table = f"""
        CREATE TABLE IF NOT EXISTS {CLICKHOUSE_DATABASE}.messages_log (
            id UUID,
            conversation_id UUID,
            role String,
            content String CODEC({CLICKHOUSE_COMPRESSION}),
            created_at DateTime64(3),
            updated_at DateTime64(3),
            metadata String CODEC({CLICKHOUSE_COMPRESSION}),
            archived_at DateTime64(3) DEFAULT now64(3)
        )
        ENGINE = MergeTree()
        PARTITION BY toYYYYMM(created_at)
        ORDER BY (conversation_id, created_at)
        TTL created_at + INTERVAL {CLICKHOUSE_TTL_DAYS} DAY
        SETTINGS index_granularity = 8192
        """
        
        await client.execute(messages_table)
        print("✅ Created table: messages_log")
        
        # Table 2: conversations_log
        conversations_table = f"""
        CREATE TABLE IF NOT EXISTS {CLICKHOUSE_DATABASE}.conversations_log (
            id UUID,
            user_id String,
            channel String,
            status String,
            started_at DateTime64(3),
            ended_at Nullable(DateTime64(3)),
            metadata String CODEC({CLICKHOUSE_COMPRESSION}),
            archived_at DateTime64(3) DEFAULT now64(3)
        )
        ENGINE = MergeTree()
        PARTITION BY toYYYYMM(started_at)
        ORDER BY (user_id, started_at)
        TTL started_at + INTERVAL {CLICKHOUSE_TTL_DAYS} DAY
        SETTINGS index_granularity = 8192
        """
        
        await client.execute(conversations_table)
        print("✅ Created table: conversations_log")
        
        # Table 3: events_log
        events_table = f"""
        CREATE TABLE IF NOT EXISTS {CLICKHOUSE_DATABASE}.events_log (
            id UUID,
            event_type String,
            conversation_id Nullable(UUID),
            user_id Nullable(String),
            payload String CODEC({CLICKHOUSE_COMPRESSION}),
            created_at DateTime64(3),
            archived_at DateTime64(3) DEFAULT now64(3)
        )
        ENGINE = MergeTree()
        PARTITION BY toYYYYMM(created_at)
        ORDER BY (event_type, created_at)
        TTL created_at + INTERVAL {CLICKHOUSE_TTL_DAYS} DAY
        SETTINGS index_granularity = 8192
        """
        
        await client.execute(events_table)
        print("✅ Created table: events_log")
        
        # Table 4: conversation_summaries_log
        summaries_table = f"""
        CREATE TABLE IF NOT EXISTS {CLICKHOUSE_DATABASE}.conversation_summaries_log (
            id UUID,
            conversation_id UUID,
            summary_text String CODEC({CLICKHOUSE_COMPRESSION}),
            summary_style String,
            token_count UInt32,
            coherence_score Nullable(Float32),
            created_at DateTime64(3),
            archived_at DateTime64(3) DEFAULT now64(3)
        )
        ENGINE = MergeTree()
        PARTITION BY toYYYYMM(created_at)
        ORDER BY (conversation_id, created_at)
        TTL created_at + INTERVAL {CLICKHOUSE_TTL_DAYS} DAY
        SETTINGS index_granularity = 8192
        """
        
        await client.execute(summaries_table)
        print("✅ Created table: conversation_summaries_log")
        
        # Verify tables
        result = await client.fetch(
            f"SELECT name FROM system.tables WHERE database = '{CLICKHOUSE_DATABASE}' AND name LIKE '%_log'"
        )
        
        print(f"\n📊 Total tables created: {len(result)}")
        for row in result:
            print(f"   - {row[0]}")
        
        print(f"\n✅ ClickHouse ETL schema setup complete!")
        print(f"   Compression: {CLICKHOUSE_COMPRESSION}")
        print(f"   TTL: {CLICKHOUSE_TTL_DAYS} days")
        print(f"   Partitioning: Monthly (toYYYYMM)")


if __name__ == "__main__":
    asyncio.run(create_tables())
