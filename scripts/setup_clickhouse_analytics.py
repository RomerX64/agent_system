"""
ClickHouse Analytics Schema Setup Script

Creates tables for L1, L2, and L3 analytics:
- analytics_basic: Rapid L1 analysis (sentiment, success)
- analytics_deep: Deep L2 analysis (quality scores, recommendations)
- analytics_patterns: L3 pattern detection (daily aggregations)

Usage:
    python scripts/setup_clickhouse_analytics.py
"""
import asyncio
import logging
from aiochclient import ChClient
from aiohttp import ClientSession
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.pc.infrastructure.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Table DDL Definitions
CREATE_ANALYTICS_BASIC = """
CREATE TABLE IF NOT EXISTS analytics_basic (
    id String DEFAULT generateUUIDv4(),
    user_id String,
    conversation_id String,
    sentiment String,
    success Bool,
    duration Float64,
    message_count UInt32,
    confidence_score Float64,
    key_issues Array(String),
    timestamp DateTime DEFAULT now(),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (timestamp, user_id)
PARTITION BY toYYYYMM(timestamp)
TTL timestamp + INTERVAL 90 DAY
SETTINGS index_granularity = 8192
"""

CREATE_ANALYTICS_DEEP = """
CREATE TABLE IF NOT EXISTS analytics_deep (
    id String DEFAULT generateUUIDv4(),
    conversation_id String,
    user_id String,
    quality_score Float64,
    coherence_score Float64,
    completeness_score Float64,
    relevance_score Float64,
    issues Array(String),
    recommendations Array(String),
    agent_performance String,
    conversation_summary String,
    timestamp DateTime DEFAULT now(),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (timestamp, conversation_id)
PARTITION BY toYYYYMM(timestamp)
TTL timestamp + INTERVAL 180 DAY
SETTINGS index_granularity = 8192
"""

CREATE_ANALYTICS_PATTERNS = """
CREATE TABLE IF NOT EXISTS analytics_patterns (
    id String DEFAULT generateUUIDv4(),
    period String,
    period_start DateTime,
    period_end DateTime,
    total_conversations UInt32,
    success_rate Float64,
    avg_duration Float64,
    avg_quality_score Float64,
    common_issues String,
    trends String,
    recommendations String,
    sentiment_distribution String,
    timestamp DateTime DEFAULT now(),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (period_start, period)
PARTITION BY toYYYYMM(period_start)
TTL period_start + INTERVAL 365 DAY
SETTINGS index_granularity = 8192
"""

# New: Detailed Conversation Analytics (for Grafana dashboards)
CREATE_CONVERSATION_ANALYTICS = """
CREATE TABLE IF NOT EXISTS conversation_analytics (
    id UInt64,
    conversation_id String,
    user_id String,

    -- Classification
    status LowCardinality(String),
    outcome LowCardinality(String),
    intent_name LowCardinality(String),
    domain_name LowCardinality(String),

    -- Characteristics
    turn_count UInt16,
    complexity LowCardinality(String),
    language LowCardinality(String),
    channel LowCardinality(String),

    -- Quality
    user_sentiment LowCardinality(String),
    reformulation_count UInt8,
    tools_used Array(String),
    agents_used Array(String),

    -- Timing (for Grafana time-series)
    started_at DateTime,
    ended_at DateTime,
    total_duration_ms UInt32,
    avg_response_time_ms UInt32,
    max_response_time_ms UInt32,
    first_response_time_ms UInt32,

    -- Tokens (for cost tracking)
    total_tokens_in UInt32,
    total_tokens_out UInt32,
    total_tokens UInt32,

    -- Errors
    has_error Bool,
    error_type LowCardinality(Nullable(String)),

    -- Feedback
    user_rating Nullable(UInt8),
    engagement_score Float32,

    -- Sensitive content
    has_sensitive_content Bool,
    sensitive_categories Array(String),

    -- ETL metadata
    synced_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (started_at, user_id, conversation_id)
PARTITION BY toYYYYMM(started_at)
TTL started_at + INTERVAL 365 DAY
SETTINGS index_granularity = 8192
"""

# New: Per-turn interaction metrics (for detailed analysis)
CREATE_INTERACTION_METRICS = """
CREATE TABLE IF NOT EXISTS interaction_metrics (
    id UInt64,
    analytics_id UInt64,
    conversation_id String,

    -- Turn info
    turn_number UInt16,
    role LowCardinality(String),

    -- Timing
    timestamp DateTime,
    response_time_ms UInt32,

    -- Tokens
    tokens_in UInt32,
    tokens_out UInt32,

    -- Agent & tools
    agent_used LowCardinality(Nullable(String)),
    tools_invoked Array(String),

    -- Content
    message_length UInt32,
    sentiment LowCardinality(Nullable(String))
) ENGINE = MergeTree()
ORDER BY (timestamp, conversation_id, turn_number)
PARTITION BY toYYYYMM(timestamp)
TTL timestamp + INTERVAL 180 DAY
SETTINGS index_granularity = 8192
"""

# Materialized Views for Quick Aggregations
CREATE_HOURLY_STATS_VIEW = """
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics_hourly_stats
ENGINE = SummingMergeTree()
ORDER BY (hour_start, sentiment)
POPULATE AS
SELECT
    toStartOfHour(timestamp) AS hour_start,
    sentiment,
    count() AS conversation_count,
    avg(duration) AS avg_duration,
    sum(success) AS success_count,
    avg(confidence_score) AS avg_confidence
FROM analytics_basic
GROUP BY hour_start, sentiment
"""

CREATE_DAILY_STATS_VIEW = """
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics_daily_stats
ENGINE = SummingMergeTree()
ORDER BY (day_start, user_id)
POPULATE AS
SELECT
    toStartOfDay(timestamp) AS day_start,
    user_id,
    count() AS conversation_count,
    avg(duration) AS avg_duration,
    sum(success) AS success_count,
    avg(confidence_score) AS avg_confidence
FROM analytics_basic
GROUP BY day_start, user_id
"""


async def setup_clickhouse():
    """Initialize ClickHouse tables and views for analytics."""
    session = None
    try:
        logger.info(f"Connecting to ClickHouse at {settings.CLICKHOUSE_URL}...")
        session = ClientSession()
        client = ChClient(session, url=settings.CLICKHOUSE_URL)

        # Test connection
        await client.execute("SELECT 1")
        logger.info("✅ ClickHouse connection successful")

        # Create Database if needed
        db_name = getattr(settings, 'CLICKHOUSE_DB', 'agent_system_analytics')
        await client.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
        await client.execute(f"USE {db_name}")
        logger.info(f"✅ Database '{db_name}' ready")

        # Create Tables
        logger.info("Creating analytics_basic table...")
        await client.execute(CREATE_ANALYTICS_BASIC)
        logger.info("✅ analytics_basic created")

        logger.info("Creating analytics_deep table...")
        await client.execute(CREATE_ANALYTICS_DEEP)
        logger.info("✅ analytics_deep created")

        logger.info("Creating analytics_patterns table...")
        await client.execute(CREATE_ANALYTICS_PATTERNS)
        logger.info("✅ analytics_patterns created")

        # New: Conversation Analytics (detailed per-conversation)
        logger.info("Creating conversation_analytics table...")
        await client.execute(CREATE_CONVERSATION_ANALYTICS)
        logger.info("✅ conversation_analytics created")

        logger.info("Creating interaction_metrics table...")
        await client.execute(CREATE_INTERACTION_METRICS)
        logger.info("✅ interaction_metrics created")

        # Create Materialized Views
        logger.info("Creating materialized views for aggregations...")
        await client.execute(CREATE_HOURLY_STATS_VIEW)
        logger.info("✅ analytics_hourly_stats view created")

        await client.execute(CREATE_DAILY_STATS_VIEW)
        logger.info("✅ analytics_daily_stats view created")

        # Verify tables exist
        tables = await client.fetch("SHOW TABLES")
        logger.info(f"\n📊 Available tables: {[t[0] for t in tables]}")

        logger.info("\n🎉 ClickHouse analytics schema setup complete!")

    except Exception as e:
        logger.error(f"❌ Setup failed: {e}")
        raise
    finally:
        if session:
            await session.close()


if __name__ == "__main__":
    asyncio.run(setup_clickhouse())
