"""
Analytics REST API

Endpoints for querying real-time and historical analytics data.
"""
import logging
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, Literal
from datetime import datetime, timedelta
from pydantic import BaseModel

from app.pc.infrastructure.analytics import AnalyticsService as ClickHouseService
from app.pc.infrastructure.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analytics", tags=["analytics"])

clickhouse = ClickHouseService(settings.CLICKHOUSE_URL)


# Response Models
class AnalyticsSummary(BaseModel):
    """Summary analytics for a time period"""
    period: str
    total_conversations: int
    success_rate: float
    avg_duration: float
    avg_confidence: float
    sentiment_distribution: dict
    top_issues: list


class TrendPoint(BaseModel):
    """Single point in a time-series trend"""
    timestamp: str
    value: float


class TrendsResponse(BaseModel):
    """Time-series trends"""
    metric: str
    period: str
    data_points: list[TrendPoint]


class AgentMetrics(BaseModel):
    """Per-agent performance metrics"""
    agent_name: str
    total_conversations: int
    success_rate: float
    avg_duration: float
    common_issues: list


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    period: Literal["1h", "24h", "7d", "30d"] = Query("24h", description="Time period")
):
    """
    Get analytics summary for specified time period.
    
    - **1h**: Last hour
    - **24h**: Last 24 hours
    - **7d**: Last 7 days
    - **30d**: Last 30 days
    """
    try:
        await clickhouse.connect()
        
        # Calculate time range
        period_hours = {"1h": 1, "24h": 24, "7d": 168, "30d": 720}
        hours = period_hours[period]
        start_time = datetime.utcnow() - timedelta(hours=hours)
        
        # Query summary stats
        query = f"""
        SELECT
            count() as total,
            avg(success) as success_rate,
            avg(duration) as avg_duration,
            avg(confidence_score) as avg_confidence,
            groupArray(sentiment) as sentiments,
            groupArray(key_issues) as all_issues
        FROM {settings.CLICKHOUSE_DB}.analytics_basic
        WHERE timestamp >= '{start_time.isoformat()}'
        """
        
        rows = await clickhouse.fetch(query)
        
        if not rows or rows[0][0] == 0:
            return AnalyticsSummary(
                period=period,
                total_conversations=0,
                success_rate=0.0,
                avg_duration=0.0,
                avg_confidence=0.0,
                sentiment_distribution={},
                top_issues=[]
            )
        
        row = rows[0]
        
        # Process sentiments
        sentiments = row[4]
        sentiment_counts = {}
        for s in sentiments:
            sentiment_counts[s] = sentiment_counts.get(s, 0) + 1
        
        # Process issues
        all_issues = row[5]
        issue_counts = {}
        for issues_array in all_issues:
            for issue in issues_array:
                issue_counts[issue] = issue_counts.get(issue, 0) + 1
        
        top_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return AnalyticsSummary(
            period=period,
            total_conversations=row[0],
            success_rate=float(row[1]),
            avg_duration=float(row[2]),
            avg_confidence=float(row[3]),
            sentiment_distribution=sentiment_counts,
            top_issues=[{"issue": issue, "count": count} for issue, count in top_issues]
        )
        
    except Exception as e:
        logger.error(f"Error fetching analytics summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        await clickhouse.close()


@router.get("/trends", response_model=TrendsResponse)
async def get_trends(
    metric: Literal["success_rate", "avg_duration", "conversation_count"] = Query("success_rate"),
    period: Literal["24h", "7d", "30d"] = Query("7d"),
    granularity: Literal["hour", "day"] = Query("day")
):
    """
    Get time-series trends for a specific metric.
    
    - **metric**: Which metric to track
    - **period**: Time range to analyze
    - **granularity**: Data point frequency (hourly or daily)
    """
    try:
        await clickhouse.connect()
        
        # Calculate time range
        period_days = {"24h": 1, "7d": 7, "30d": 30}
        days = period_days[period]
        start_time = datetime.utcnow() - timedelta(days=days)
        
        # Build query based on granularity
        time_func = "toStartOfHour" if granularity == "hour" else "toStartOfDay"
        
        metric_expr = {
            "success_rate": "avg(success)",
            "avg_duration": "avg(duration)",
            "conversation_count": "count()"
        }[metric]
        
        query = f"""
        SELECT
            {time_func}(timestamp) as time_bucket,
            {metric_expr} as metric_value
        FROM {settings.CLICKHOUSE_DB}.analytics_basic
        WHERE timestamp >= '{start_time.isoformat()}'
        GROUP BY time_bucket
        ORDER BY time_bucket
        """
        
        rows = await clickhouse.fetch(query)
        
        data_points = [
            TrendPoint(
                timestamp=row[0].isoformat() if hasattr(row[0], 'isoformat') else str(row[0]),
                value=float(row[1])
            )
            for row in rows
        ]
        
        return TrendsResponse(
            metric=metric,
            period=period,
            data_points=data_points
        )
        
    except Exception as e:
        logger.error(f"Error fetching trends: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        await clickhouse.close()


@router.get("/agent/{agent_name}/metrics", response_model=AgentMetrics)
async def get_agent_metrics(
    agent_name: str,
    period: Literal["24h", "7d", "30d"] = Query("7d")
):
    """
    Get performance metrics for a specific agent.
    """
    try:
        await clickhouse.connect()
        
        period_days = {"24h": 1, "7d": 7, "30d": 30}
        days = period_days[period]
        start_time = datetime.utcnow() - timedelta(days=days)
        
        # Note: In production, you'd filter by agent_name in the query
        # For now, we aggregate all conversations
        query = f"""
        SELECT
            count() as total,
            avg(success) as success_rate,
            avg(duration) as avg_duration,
            groupArray(key_issues) as all_issues
        FROM {settings.CLICKHOUSE_DB}.analytics_basic
        WHERE timestamp >= '{start_time.isoformat()}'
        """
        
        rows = await clickhouse.fetch(query)
        
        if not rows or rows[0][0] == 0:
            return AgentMetrics(
                agent_name=agent_name,
                total_conversations=0,
                success_rate=0.0,
                avg_duration=0.0,
                common_issues=[]
            )
        
        row = rows[0]
        
        # Process issues
        all_issues = row[3]
        issue_counts = {}
        for issues_array in all_issues:
            for issue in issues_array:
                issue_counts[issue] = issue_counts.get(issue, 0) + 1
        
        common_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        return AgentMetrics(
            agent_name=agent_name,
            total_conversations=row[0],
            success_rate=float(row[1]),
            avg_duration=float(row[2]),
            common_issues=[{"issue": issue, "count": count} for issue, count in common_issues]
        )
        
    except Exception as e:
        logger.error(f"Error fetching agent metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        await clickhouse.close()


@router.get("/health")
async def analytics_health():
    """Health check for analytics service"""
    try:
        await clickhouse.connect()
        await clickhouse.execute("SELECT 1")
        await clickhouse.close()
        return {"status": "healthy", "clickhouse": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}
