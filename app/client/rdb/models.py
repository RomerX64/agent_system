from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Boolean, Text, JSON, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.pc.infrastructure.database import Base

class Table(Base):
    __tablename__ = "tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    table_number: Mapped[int] = mapped_column(unique=True, index=True)
    capacity: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String, nullable=True) # e.g., "Patio", "Main Hall"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="table")

class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_name: Mapped[str] = mapped_column(String, index=True)
    customer_contact: Mapped[str] = mapped_column(String, index=True)  # Phone or Email
    reservation_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    guest_count: Mapped[int] = mapped_column(Integer)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=120)
    status: Mapped[str] = mapped_column(String, default="CONFIRMED")  # CONFIRMED, CANCELLED, COMPLETED
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    special_requests: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, onupdate=datetime.utcnow)

    # Calendar sync fields
    external_calendar_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id"))
    table: Mapped["Table"] = relationship(back_populates="reservations")


class CalendarSync(Base):
    """Tracks connected external calendars for reservation sync."""
    __tablename__ = "calendar_syncs"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), index=True)  # google_calendar, icalendar
    calendar_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Google Calendar ID
    ics_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # iCal export URL
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sync_errors: Mapped[int] = mapped_column(Integer, default=0)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# =============================================================================
# PRODUCT & ORDER MODELS (Purchase Flow)
# =============================================================================

class Product(Base):
    """Product catalog with inventory and Qdrant vectorization tracking."""
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[float] = mapped_column(Float)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    sku: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True, index=True)
    image_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    # Qdrant sync
    vectorized: Mapped[bool] = mapped_column(Boolean, default=False)
    vectorized_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, onupdate=datetime.utcnow)

    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="product")


class Order(Base):
    """Customer orders."""
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_name: Mapped[str] = mapped_column(String(200))
    customer_contact: Mapped[str] = mapped_column(String(200), index=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")  # PENDING, CONFIRMED, SHIPPED, COMPLETED, CANCELLED
    total: Mapped[float] = mapped_column(Float, default=0.0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, onupdate=datetime.utcnow)

    items: Mapped[list["OrderItem"]] = relationship(back_populates="order")


class OrderItem(Base):
    """Line items in an order."""
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Float)

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(back_populates="order_items")


# =============================================================================
# EMBEDDING JOBS (Document Processing Flow)
# =============================================================================

class EmbeddingJob(Base):
    """Tracks document embedding processing jobs."""
    __tablename__ = "embedding_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str] = mapped_column(String(500))
    file_path: Mapped[str] = mapped_column(String(1000))
    file_type: Mapped[str] = mapped_column(String(50))  # pdf, docx, xlsx, txt, csv
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    collection_name: Mapped[str] = mapped_column(String(200), index=True, default="knowledge_base")
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)  # queued, processing, completed, failed
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


# =============================================================================
# CONVERSATION & MESSAGE MODELS (for Context Engineering / ETL)
# =============================================================================

class Conversation(Base):
    """
    Represents a conversation session between a user and the system.
    Used for context loading, analytics, and ETL to ClickHouse.
    """
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    channel: Mapped[str] = mapped_column(String(32))  # whatsapp, telegram, web, call
    status: Mapped[str] = mapped_column(String(16), default="active")  # active, ended, archived
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)

    # ETL archival fields
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", order_by="Message.created_at")


class Message(Base):
    """
    Represents a single message in a conversation.
    Stores both user and assistant messages for context history.
    """
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user, assistant, system
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)

    # ETL archival fields
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


# =============================================================================
# LANGGRAPH CHECKPOINT MODEL
# =============================================================================

class GraphCheckpoint(Base):
    """
    Stores LangGraph state checkpoints for conversation persistence.
    Required by PostgresSaver for state recovery.
    """
    __tablename__ = "graph_checkpoints"

    thread_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    checkpoint_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    parent_checkpoint_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    checkpoint: Mapped[bytes] = mapped_column(Text)  # Serialized state (JSON)
    extra_data: Mapped[bytes] = mapped_column("metadata", Text)    # Serialized metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# =============================================================================
# CONTEXT ENGINEERING: CONVERSATION SUMMARIES
# =============================================================================

class ConversationSummary(Base):
    """
    Stores compressed summaries of conversations for long-term context.
    Used by ContextCache for progressive summarization strategy.
    """
    __tablename__ = "conversation_summaries"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    summary: Mapped[str] = mapped_column(Text)
    message_count: Mapped[int] = mapped_column(Integer)
    strategy_used: Mapped[str] = mapped_column(String(32))  # full, sliding, progressive, aggressive
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)


# =============================================================================
# ANALYTICS EVENTS
# =============================================================================

class AnalyticsEvent(Base):
    """
    Stores analytics events before ETL to ClickHouse.
    Temporary PostgreSQL storage for 30 days.
    """
    __tablename__ = "analytics_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    conversation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    # ETL archival fields
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


# =============================================================================
# ANALYTICS CATALOGS (Normalized tables to avoid duplicates)
# =============================================================================

class UserIntent(Base):
    """
    Catalog of user intents for normalized analytics.
    Prevents duplicate intent entries across conversations.
    """
    __tablename__ = "user_intents"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # search_info, code_request, support
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(32))  # informational, transactional, creative, support

    # Relationships
    conversations: Mapped[list["ConversationAnalytics"]] = relationship(back_populates="intent")


class ConversationDomain(Base):
    """
    Catalog of conversation domains/topics.
    """
    __tablename__ = "conversation_domains"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # technology, business, health
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    conversations: Mapped[list["ConversationAnalytics"]] = relationship(back_populates="domain")


# =============================================================================
# CONVERSATION ANALYTICS (Main metrics per conversation)
# =============================================================================

class ConversationAnalytics(Base):
    """
    Comprehensive analytics for each conversation.
    Designed for ETL to ClickHouse and visualization in Grafana.
    """
    __tablename__ = "conversation_analytics"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(String(64), ForeignKey("conversations.id"), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)

    # === CLASSIFICATION ===
    status: Mapped[str] = mapped_column(String(16), index=True)  # completed, incomplete, abandoned, unclear
    outcome: Mapped[str] = mapped_column(String(16))  # resolved, partial, unresolved
    intent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("user_intents.id"), nullable=True)
    domain_id: Mapped[Optional[int]] = mapped_column(ForeignKey("conversation_domains.id"), nullable=True)

    # === CHARACTERISTICS ===
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    complexity: Mapped[str] = mapped_column(String(16))  # simple, medium, complex
    language: Mapped[str] = mapped_column(String(8), default="es")  # ISO code
    channel: Mapped[str] = mapped_column(String(32))  # whatsapp, telegram, web, call

    # === QUALITY & EXPERIENCE ===
    user_sentiment: Mapped[str] = mapped_column(String(16))  # positive, neutral, negative, frustrated
    reformulation_count: Mapped[int] = mapped_column(Integer, default=0)  # How many times user rephrased
    tools_used: Mapped[dict] = mapped_column(JSON, default=list)  # ["rag", "code", "search"]
    agents_used: Mapped[dict] = mapped_column(JSON, default=list)  # ["rag_agent", "restaurant_agent"]

    # === TIMING METRICS (for Grafana) ===
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    total_duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    avg_response_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    max_response_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    first_response_time_ms: Mapped[int] = mapped_column(Integer, default=0)

    # === TOKEN METRICS (for cost tracking) ===
    total_tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)

    # === ERROR TRACKING ===
    has_error: Mapped[bool] = mapped_column(Boolean, default=False)
    error_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # refusal, incomprehension, timeout, technical

    # === FEEDBACK ===
    user_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5
    user_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    engagement_score: Mapped[float] = mapped_column(Float, default=0.0)  # 0.0 - 1.0

    # === SENSITIVE CONTENT ===
    has_sensitive_content: Mapped[bool] = mapped_column(Boolean, default=False)
    sensitive_categories: Mapped[dict] = mapped_column(JSON, default=list)  # ["medical", "legal", "privacy"]

    # === METADATA ===
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    # ETL
    synced_to_clickhouse: Mapped[bool] = mapped_column(Boolean, default=False)
    synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    conversation: Mapped["Conversation"] = relationship()
    intent: Mapped[Optional["UserIntent"]] = relationship(back_populates="conversations")
    domain: Mapped[Optional["ConversationDomain"]] = relationship(back_populates="conversations")
    interactions: Mapped[list["InteractionMetric"]] = relationship(back_populates="analytics")


# =============================================================================
# INTERACTION METRICS (Per-turn metrics)
# =============================================================================

class InteractionMetric(Base):
    """
    Metrics for each turn/interaction in a conversation.
    Enables detailed time-series analysis in Grafana.
    """
    __tablename__ = "interaction_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    analytics_id: Mapped[int] = mapped_column(ForeignKey("conversation_analytics.id"), index=True)
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)

    # === TURN INFO ===
    turn_number: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))  # user, assistant

    # === TIMING ===
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0)  # Time to generate response

    # === TOKEN USAGE ===
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)

    # === AGENT & TOOLS ===
    agent_used: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tools_invoked: Mapped[dict] = mapped_column(JSON, default=list)  # ["search_knowledge_base"]

    # === CONTENT ANALYSIS ===
    message_length: Mapped[int] = mapped_column(Integer, default=0)
    sentiment: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # For user messages

    # === METADATA ===
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)

    # Relationships

    # Relationship with Analytics (optional/future)
    analytics: Mapped["ConversationAnalytics"] = relationship(back_populates="interactions")


# =============================================================================
# AGENT CONFIGURATION
# =============================================================================

class AgentConfig(Base):
    """
    Dynamic configuration for agents.
    Allows changing prompts and parameters without redeploying.
    """
    __tablename__ = "agent_configs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    system_prompt: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(64), default="gpt-4o-mini")
    temperature: Mapped[float] = mapped_column(Float, default=0.7)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    extra_data: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, onupdate=datetime.utcnow)

