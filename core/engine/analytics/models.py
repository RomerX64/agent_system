from datetime import datetime
from typing import Optional, Dict, List
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from app.pc.infrastructure.database import Base

class ConversationAnalyticsBasic(Base):
    """
    L1 Analytics: Rapid classification of conversations.
    """
    __tablename__ = "conversation_analytics_basic"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    conversation_id: Mapped[str] = mapped_column(String, index=True, unique=True)
    
    # Basic Metrics
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Classification
    sentiment: Mapped[str] = mapped_column(String)  # positive, neutral, negative
    success_status: Mapped[str] = mapped_column(String)  # success, failure
    requires_deep_analysis: Mapped[bool] = mapped_column(default=False)
    
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class ConversationAnalyticsDeep(Base):
    """
    L2 Analytics: Deep quality analysis for problematic conversations.
    """
    __tablename__ = "conversation_analytics_deep"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    conversation_id: Mapped[str] = mapped_column(String, ForeignKey("conversation_analytics_basic.conversation_id"), unique=True)
    
    # Quality Assessment
    quality_score: Mapped[int] = mapped_column(Integer)  # 0-10
    
    # Detailed Analysis (JSON)
    strengths: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    weaknesses: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    issues_detected: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    recommendations: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class AnalyticsPatterns(Base):
    """
    L3 Analytics: Global patterns and trends over time periods.
    """
    __tablename__ = "analytics_patterns"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    
    conversations_analyzed: Mapped[int] = mapped_column(Integer)
    
    # Pattern Data
    patterns_detected: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    trends: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    alerts: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    actionables: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
