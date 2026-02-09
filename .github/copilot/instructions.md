# GitHub Copilot Instructions - Intelligent Agent System
# Complete Development Guidelines & Conventions
# Last Updated: February 1, 2026

## Table of Contents
1. [Project Overview](#project-overview)
2. [Tech Stack](#tech-stack)
3. [Architecture & Patterns](#architecture--patterns)
4. [Code Conventions](#code-conventions)
5. [Development Workflows](#development-workflows)
6. [Common Patterns](#common-patterns)
7. [Troubleshooting](#troubleshooting)

---

## Project Overview

### Mission
Build a **multi-client intelligent messaging platform** that handles thousands of messages per minute using autonomous agents, with complete observability and dynamic context management.

**Not a chatbot** → Complex orchestration system with:
- Multi-client isolation
- Advanced context memory strategies
- RAG-powered information retrieval
- Event-driven analytics pipeline
- 9-layer security architecture

### Key Characteristics
- **Scalable**: Handles 10k req/min through burst protection buffers
- **Observable**: Complete trace from webhook → LLM response → storage
- **Modular**: Plug & play client logic without touching core
- **Resilient**: Fallback LLM providers, rate limiting, error recovery
- **Data-Driven**: Event-based analytics with L1/L2/L3 engines

---

## Tech Stack

### Core Framework
- **Python 3.11+** with type hints and async/await
- **FastAPI**: Web framework with built-in OpenAPI
- **Pydantic v2**: Data validation and settings management
- **SQLAlchemy 2.0** (AsyncORM): Async-first database ORM

### AI & Agents
- **LangChain**: LLM orchestration and chain management
- **LangGraph**: Agent graph orchestration (state machines for agents)
- **OpenAI GPT-4o-mini**: Primary LLM (fast, cost-effective)
- **Google Gemini**: Fallback LLM (resilience)

### Data & Persistence
- **PostgreSQL**: Transactional data (conversations, users, reservations)
- **Redis**: Session cache, rate limiting, job queues
- **ClickHouse**: Time-series analytics (events, metrics, patterns)
- **Qdrant**: Vector database for RAG (semantic search)
- **MinIO**: S3-compatible cold storage for archived data

### Infrastructure & Observability
- **Docker Compose**: Local development orchestration
- **ARQ**: Async job queue (better than Celery for async code)
- **Prometheus**: Metrics collection
- **Grafana**: Dashboards and alerting
- **structlog**: Structured JSON logging
- **FastAPI-Limiter**: Rate limiting middleware

### Testing & Quality
- **pytest**: Test framework with async support
- **pytest-asyncio**: Async test runner
- **pytest-mock**: Mocking and patching
- **Docker Compose**: Full stack testing

---

## Architecture & Patterns

### 1. **8-Layer Architecture**

```
┌──────────────────────────────────────────────┐
│  Layer 8: Security Perimeter                 │  Rate limiting, CORS, auth validation
│  (Ingress Protection)                        │
├──────────────────────────────────────────────┤
│  Layer 7: Channels (Webhooks)                │  WhatsApp, Telegram, Twilio, HTTP
├──────────────────────────────────────────────┤
│  Layer 6: Queue System (ARQ)                 │  Priority queues, burst handling
├──────────────────────────────────────────────┤
│  Layer 5: Context Engine                     │  Memory strategies, token optimization
├──────────────────────────────────────────────┤
│  Layer 4: Multi-Agent Orchestration          │  Supervisor, agent routing
├──────────────────────────────────────────────┤
│  Layer 3: Agent & Tool Execution             │  LangChain chains, structured tools
├──────────────────────────────────────────────┤
│  Layer 2: Analytics Pipeline                 │  L1/L2/L3 engines, event processing
├──────────────────────────────────────────────┤
│  Layer 1: Data & Persistence                 │  DB, Cache, Storage, Archives
└──────────────────────────────────────────────┘
```

### 2. **Core/Client Separation Pattern**

**Principle**: Immutable core infrastructure + modular client business logic

```
app/
├── pc/                          ← PLATFORM CORE (Immutable)
│   ├── api/                     ← FastAPI endpoints & webhooks
│   ├── infrastructure/          ← DB, Cache, APIs, Monitoring
│   ├── services/                ← Shared business logic (queues, auth, analytics)
│   ├── workers/                 ← ARQ task handlers
│   └── interfaces/              ← Internal contracts (STTStrategy, etc)
│
└── client/                      ← CLIENT LOGIC (Replaceable)
    ├── graph/                   ← Agent definitions & flows
    ├── tools/                   ← Business tools (Reservation, CRM, etc)
    ├── rdb/                     ← Client-specific database models
    └── config/                  ← Client configuration

core/                           ← IMMUTABLE CORE ENGINE
├── abstraction/interfaces.py    ← Protocol definitions (IAgent, ITool, etc)
├── agents/registry.py           ← Agent registry system
├── engine/                      ← Supervisor, graph, checkpoint
├── events.py                    ← Event system
└── processing/processor.py      ← Message processor
```

**Key Rules**:
1. ✅ Core code CANNOT import from app.pc or app.client
2. ✅ app.pc can import from core
3. ✅ app.client can import from core and use app.pc services
4. ✅ No circular dependencies ever

### 3. **Protocol-Based Interfaces (Structural Subtyping)**

**Don't use inheritance for cross-layer contracts** → Use typing.Protocol

```python
# Define in core/abstraction/interfaces.py
from typing import Protocol, runtime_checkable

@runtime_checkable
class IAgent(Protocol):
    """Contract for all agents"""
    name: str
    description: str
    tools: List[ITool]

    async def process_message(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Any:
        ...

# Implementation (NO inheritance needed!)
class RestaurantAgent:
    name = "restaurant_agent"
    description = "..."
    tools = [CheckAvailability(), CreateReservation(), ...]

    async def process_message(self, message, context=None):
        # ... implementation
        return response
```

**Benefits**:
- ✅ Loose coupling (implementations don't inherit)
- ✅ Multiple implementations per protocol
- ✅ Easier testing (mock anything with the right structure)
- ✅ Dynamic composition (protocols as duck typing)

### 4. **Agent Registry Pattern**

All agents self-register on initialization:

```python
# In app/client/graph/agent.py
class RestaurantAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="restaurant_agent",
            description="Restaurant reservations"
        )
        # Auto-register with registry
        AgentRegistry.register(self)

# Later, in workers or supervisor
agent = AgentRegistry.get("restaurant_agent")
if agent:
    response = await agent.process_message(message, context)
```

**Key Points**:
- Agents are singletons registered at startup
- Supervisor routes based on intent (not hardcoded)
- Support for multi-agent workflows (chain multiple agents)

### 5. **Event-Driven Architecture**

All significant operations emit events:

```python
from core.events import EventManager, EventTypes

# Publish event
await event_manager.publish(
    channel="analytics",
    event_type=EventTypes.CONVERSATION_ENDED,
    data={
        "user_id": sender_id,
        "conversation_id": conv_id,
        "duration": duration,
        "success": success,
        "message_count": msg_count
    }
)

# Worker subscribes to events and processes
async def process_analytics_l1(ctx, payload: dict):
    # L1 engine: Quick metrics (real-time dashboard)
    # L2 engine: Quality checks (delayed, expensive)
    # L3 engine: Pattern detection (batch, ML models)
    pass
```

**Event Types** (from core/events.py):
- `CONVERSATION_STARTED`
- `CONVERSATION_ENDED`
- `MESSAGE_RECEIVED`
- `MESSAGE_SENT`
- `AGENT_INVOKED`
- `TOOL_EXECUTED`
- `ERROR_OCCURRED`
- `ANALYTICS_PROCESSED`

### 6. **Async-First Development**

ALL I/O operations must be async:

```python
# ✅ CORRECT
async def fetch_data():
    async with session.begin() as conn:
        result = await conn.execute(select(User))
        return result.scalars().all()

# ❌ WRONG (synchronous I/O blocks event loop)
def fetch_data():
    with session() as conn:
        return conn.query(User).all()

# ✅ CORRECT (async HTTP)
async def call_api():
    async with httpx.AsyncClient() as client:
        response = await client.get("https://api.example.com")
        return response.json()

# ❌ WRONG (blocks event loop)
def call_api():
    response = requests.get("https://api.example.com")
    return response.json()
```

---

## Code Conventions

### Python Naming

| Type | Convention | Example |
|------|-----------|---------|
| Classes | PascalCase | `RestaurantAgent`, `DatabaseManager`, `ChatOpenAI` |
| Functions/Methods | snake_case | `process_message`, `check_availability`, `emit_event` |
| Constants | UPPER_SNAKE_CASE | `MAX_RETRIES`, `DEFAULT_TIMEOUT`, `QUEUE_PREFIX` |
| Private members | _leading_underscore | `_internal_helper`, `_setup_connection` |
| Async functions | async def | `async def process_message()` (not "aprocess") |
| Booleans | is_, has_, can_ | `is_valid`, `has_tools`, `can_process` |

### Type Hints (Required for public APIs)

```python
from typing import Optional, Dict, List, Any, Union

# ✅ Functions
async def process_message(
    message: str,
    context: Optional[Dict[str, Any]] = None,
    timeout: int = 30
) -> str:
    """Process a user message and return response.

    Args:
        message: User input text
        context: Optional context dict with sender_id, chat_history
        timeout: Max seconds to wait for response

    Returns:
        Response string from agent

    Raises:
        TimeoutError: If response takes > timeout seconds
        ValueError: If message is empty
    """
    pass

# ✅ Classes
class Agent:
    name: str
    description: str
    tools: List[Tool] = []

    async def process_message(self, message: str) -> Dict[str, Any]:
        pass
```

### Docstring Format (Google Style)

```python
async def process_message(message: str, context: Optional[Dict] = None) -> str:
    """
    Process user message through agent chain with context.

    This function handles the core message processing logic:
    1. Load chat history from context
    2. Build prompt with system + history + user message
    3. Invoke LangChain agent with tools
    4. Stream response if applicable
    5. Emit analytics event

    Args:
        message: Raw user input text
        context: Optional context dict containing:
            - sender_id (str): Unique user identifier
            - chat_history (List[Dict]): Previous messages
            - user_data (Dict): User profile information

    Returns:
        Response text from agent

    Raises:
        ValueError: If message is empty or > 4096 chars
        TimeoutError: If LLM response takes > 30 seconds
        RuntimeError: If agent is not registered

    Examples:
        >>> message = "Can I reserve a table for 4 at 7pm?"
        >>> context = {
        ...     "sender_id": "whatsapp_1234567890",
        ...     "chat_history": [{"role": "user", "content": "Hi"}]
        ... }
        >>> response = await process_message(message, context)
        >>> print(response)
        "Sure! I can help you make a reservation..."
    """
```

### File & Directory Structure

```
app/
├── __init__.py          # Empty, marks as package
├── pc/                  # Platform Core
│   ├── __init__.py
│   ├── main.py          # FastAPI app initialization
│   │
│   ├── api/             # API Layer
│   │   ├── v1/
│   │   │   ├── ingress/
│   │   │   │   └── router.py    # Webhook endpoints
│   │   │   ├── messages/
│   │   │   │   └── router.py    # Message API
│   │   │   └── health/
│   │   │       └── router.py    # Health checks
│   │   └── dependencies.py      # Shared dependencies
│   │
│   ├── infrastructure/  # Technical Infrastructure
│   │   ├── config.py            # Settings/environment variables
│   │   ├── database.py          # PostgreSQL connection
│   │   ├── cache/
│   │   │   └── redis.py         # Redis client
│   │   ├── vector/
│   │   │   └── qdrant.py        # Qdrant vector DB
│   │   ├── analytics.py         # ClickHouse connection
│   │   ├── monitoring.py        # Prometheus metrics
│   │   └── logging_config.py    # structlog setup
│   │
│   ├── services/        # Business Services
│   │   ├── queue/
│   │   │   ├── connection.py    # ARQ pool management
│   │   │   ├── definitions.py   # Queue/Task names
│   │   │   └── handlers.py      # Task handlers
│   │   ├── context/
│   │   │   ├── strategies.py    # Memory strategies
│   │   │   └── manager.py       # Context lifecycle
│   │   ├── security/
│   │   │   ├── auth.py          # Authentication
│   │   │   ├── rate_limiter.py  # Rate limiting
│   │   │   └── validators.py    # Input validation
│   │   ├── analytics_service.py # Analytics L1/L2/L3
│   │   └── etl_service.py       # ETL pipeline
│   │
│   ├── workers/         # Async Task Handlers
│   │   ├── __init__.py
│   │   ├── main.py              # Worker pool setup
│   │   ├── processing.py        # process_message task
│   │   ├── analytics.py         # analytics_l1, l2, l3 tasks
│   │   └── summarizer.py        # Context summarization
│   │
│   └── interfaces/      # Internal Contracts
│       ├── stt_strategy.py      # Speech-to-text interface
│       └── tts_strategy.py      # Text-to-speech interface
│
└── client/              # Client-Specific Logic
    ├── __init__.py
    ├── graph/           # Agent Definitions
    │   ├── __init__.py
    │   ├── agent.py             # Base agent classes
    │   └── restaurant/
    │       └── main.py          # RestaurantAgent definition
    │
    ├── tools/           # Business Tools
    │   ├── __init__.py
    │   └── reservation_tools.py # Reservation-specific tools
    │
    ├── rdb/             # Client Database Models
    │   ├── __init__.py
    │   └── models.py            # SQLAlchemy ORM models
    │
    ├── config/          # Client Configuration
    │   └── settings.py          # Client-specific settings
    │
    └── vector/          # Client Vector Data
        └── init_qdrant.py       # Qdrant collection setup

core/                   # Immutable Core Engine
├── __init__.py
├── abstraction/         # Protocol Interfaces
│   └── interfaces.py    # IAgent, ITool, IMemory, etc.
│
├── agents/              # Agent Registry
│   └── registry.py      # AgentRegistry, BaseAgent
│
├── engine/              # Agent Execution Engine
│   ├── supervisor.py    # Agent routing & supervision
│   ├── graph.py         # LangGraph integration
│   └── checkpoint.py    # State persistence
│
├── events.py            # Event system
├── processing/          # Core Processing
│   └── processor.py     # MessageProcessor
│
└── prompts/             # System Prompts
    └── analytics.py     # LLM prompts for analytics
```

---

## Development Workflows

### Creating a New Agent

1. **Define the agent class** in `app/client/graph/`:

```python
# app/client/graph/restaurant_agent.py
from typing import Any, Dict, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import create_tool_calling_agent, AgentExecutor

from core.agents.registry import BaseAgent, AgentRegistry
from app.client.tools.reservation_tools import CheckAvailability, CreateReservation

class RestaurantAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="restaurant_agent",
            description="Handles restaurant table reservations and bookings"
        )

        # Register self
        AgentRegistry.register(self)

        # Initialize tools
        self.tools = [CheckAvailability(), CreateReservation()]

        # Setup LLM with fallback
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

        # Build chain
        prompt = ChatPromptTemplate.from_messages([...])
        agent = create_tool_calling_agent(self.llm, self.tools, prompt)
        self.agent_executor = AgentExecutor(agent=agent, tools=self.tools)

    async def process_message(self, message: str, context: Optional[Dict[str, Any]] = None) -> str:
        chat_history = context.get("chat_history", []) if context else []

        result = await self.agent_executor.ainvoke({
            "input": message,
            "chat_history": chat_history
        })

        return result.get("output", "")
```

2. **Import in** `app/client/graph/__init__.py`:

```python
# This ensures agent is registered on app startup
from app.client.graph.restaurant_agent import RestaurantAgent
```

3. **Ensure it's loaded** in `app/pc/main.py`:

```python
import app.client.graph  # Loads and registers all agents
```

### Creating a New Tool

1. **Define tool class** in `app/client/tools/`:

```python
# app/client/tools/reservation_tools.py
from typing import Optional
from core.abstraction.interfaces import ITool
from app.pc.infrastructure.database import DatabaseManager

class CheckAvailability(ITool):
    name = "check_availability"
    description = "Check if restaurant has tables available at given time"

    async def execute(
        self,
        date: str,        # YYYY-MM-DD format
        time: str,        # HH:MM format
        party_size: int
    ) -> Dict[str, Any]:
        """
        Check availability and return status.

        Returns:
            {
                "available": bool,
                "tables": List[Table],
                "message": str
            }
        """
        db = DatabaseManager()

        try:
            # Query database
            tables = await db.check_availability(date, time, party_size)

            return {
                "available": len(tables) > 0,
                "tables": [t.to_dict() for t in tables],
                "message": f"Found {len(tables)} available tables"
            }
        except Exception as e:
            # Emit failure event
            await event_manager.publish(
                channel="analytics",
                event_type=EventTypes.TOOL_EXECUTED,
                data={
                    "tool_name": self.name,
                    "success": False,
                    "error": str(e)
                }
            )
            raise
```

2. **Use in agent**:

```python
class RestaurantAgent(BaseAgent):
    def __init__(self):
        self.tools = [CheckAvailability(), CreateReservation(), ...]
```

### Running Tests

```bash
# Unit tests (no external services)
pytest tests/unit/ -v

# Integration tests (with Docker services)
pytest tests/integration/ -v

# Specific test file
pytest tests/test_restaurant_agent.py::test_process_message -v

# With coverage
pytest --cov=app --cov=core tests/ --cov-report=html

# Async tests
pytest -m asyncio tests/test_async_operations.py
```

### Running Locally

```bash
# Start all services
docker compose up -d

# Check services are healthy
python scripts/verify_infra.py

# Run development server
python -m uvicorn app.pc.main:app --reload --host 0.0.0.0 --port 8000

# Run worker
python -m arq app.pc.workers.main.worker_main
```

---

## Common Patterns

### Pattern 1: Async Database Query

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.pc.infrastructure.database import DatabaseManager

async def get_user_profile(user_id: str, db: DatabaseManager) -> Optional[User]:
    """Fetch user profile from database."""
    async with db.session() as session:
        stmt = select(User).where(User.id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        return user
```

### Pattern 2: Emit Analytics Event

```python
from core.events import EventManager, EventTypes

async def process_and_emit(message: str) -> str:
    """Process message and emit event."""
    start_time = time.time()

    try:
        response = await agent.process_message(message)
        duration = time.time() - start_time

        await event_manager.publish(
            channel="analytics",
            event_type=EventTypes.MESSAGE_SENT,
            data={
                "duration": duration,
                "success": True,
                "response_length": len(response)
            }
        )
        return response
    except Exception as e:
        await event_manager.publish(
            channel="analytics",
            event_type=EventTypes.ERROR_OCCURRED,
            data={"error": str(e)}
        )
        raise
```

### Pattern 3: Tool with Structured Output

```python
from pydantic import BaseModel, Field

class ReservationResult(BaseModel):
    """Structured output from reservation tool."""
    success: bool
    reservation_id: Optional[str] = None
    confirmation: Optional[str] = None
    error_message: Optional[str] = None

class CreateReservation(ITool):
    name = "create_reservation"
    description = "Create a new table reservation"

    async def execute(
        self,
        date: str,
        time: str,
        party_size: int,
        customer_name: str,
        customer_phone: str
    ) -> ReservationResult:
        """Create reservation with validation."""
        # Validate inputs
        if party_size < 1 or party_size > 20:
            return ReservationResult(
                success=False,
                error_message="Party size must be 1-20"
            )

        # Create reservation
        db = DatabaseManager()
        try:
            res = await db.create_reservation(...)
            return ReservationResult(
                success=True,
                reservation_id=res.id,
                confirmation=f"Reservation confirmed for {date} at {time}"
            )
        except Exception as e:
            return ReservationResult(
                success=False,
                error_message=str(e)
            )
```

### Pattern 4: ARQ Worker Task

```python
# app/pc/workers/processing.py
import logging
from core.agents.registry import AgentRegistry
from core.events import EventManager, EventTypes

logger = logging.getLogger(__name__)

async def process_message(ctx, payload: dict):
    """
    ARQ worker task to process incoming messages.

    Args:
        ctx: ARQ context (provides redis, job_id, etc.)
        payload: Message payload from queue
            {
                "message_id": str,
                "sender_id": str,
                "content": str,
                "channel_type": str,
                "metadata": dict
            }
    """
    message_id = payload.get("message_id")
    sender_id = payload.get("sender_id")
    content = payload.get("content")

    logger.info(f"Processing message {message_id} from {sender_id}")

    try:
        # Get agent from registry
        agent = AgentRegistry.get("restaurant_agent")
        if not agent:
            raise RuntimeError("Agent not found in registry")

        # Build context
        context = {
            "sender_id": sender_id,
            "message_id": message_id,
            "chat_history": []  # TODO: Load from DB
        }

        # Process message
        response = await agent.process_message(content, context)

        # Emit success event
        await event_manager.publish(
            channel="analytics",
            event_type=EventTypes.CONVERSATION_ENDED,
            data={
                "user_id": sender_id,
                "message_id": message_id,
                "success": True,
                "response_length": len(response)
            }
        )

        return response

    except Exception as e:
        logger.error(f"Failed to process message: {e}")

        # Emit failure event
        await event_manager.publish(
            channel="analytics",
            event_type=EventTypes.ERROR_OCCURRED,
            data={
                "message_id": message_id,
                "error": str(e)
            }
        )
        raise
```

### Pattern 5: FastAPI Endpoint with Validation

```python
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/messages", tags=["messages"])

class MessageRequest(BaseModel):
    """Request schema for incoming message."""
    sender_id: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=1, max_length=4096)
    channel_type: str = Field(default="text", regex="^(text|voice)$")

class MessageResponse(BaseModel):
    """Response schema."""
    message_id: str
    status: str
    response: Optional[str] = None
    error: Optional[str] = None

@router.post("/process", response_model=MessageResponse)
async def process_message(
    request: MessageRequest,
    queue = Depends(get_queue)
) -> MessageResponse:
    """
    Process incoming message.

    Validation happens automatically via Pydantic:
    - sender_id: required, 1-100 chars
    - content: required, 1-4096 chars
    - channel_type: must be "text" or "voice"
    """
    try:
        # Enqueue job
        job = await queue.enqueue(
            "process_message",
            payload={
                "message_id": generate_message_id(),
                "sender_id": request.sender_id,
                "content": request.content,
                "channel_type": request.channel_type
            }
        )

        return MessageResponse(
            message_id=job.id,
            status="queued"
        )

    except Exception as e:
        logger.error(f"Failed to enqueue message: {e}")
        raise HTTPException(status_code=500, detail=str(e))
```

---

## Troubleshooting

### Issue: "Agent not found in registry"

**Cause**: Agent wasn't imported/registered at startup

**Solution**:
1. Ensure agent is defined in `app/client/graph/agent.py`
2. Verify it has `AgentRegistry.register(self)` in `__init__`
3. Check that `app.client.graph` is imported in `app/pc/main.py`
4. Verify agent name matches registry lookup: `AgentRegistry.get("agent_name")`

```python
# In app/pc/main.py
import app.client.graph  # THIS MUST BE HERE
```

### Issue: Async/Await errors ("RuntimeError: Event loop is closed")

**Cause**: Mixing sync and async code, or improper async context

**Solution**:
```python
# ✅ Correct: Use async context
async def handler():
    async with session.begin() as conn:
        result = await conn.execute(query)

# ❌ Wrong: Sync code in async function
async def handler():
    result = session.query(User).all()  # BLOCKS EVENT LOOP

# ❌ Wrong: Missing await
async def handler():
    result = fetch_data()  # Should be: await fetch_data()
```

### Issue: "Type checking failed" or protocol not matching

**Cause**: Implementation doesn't match protocol structure

**Solution**:
```python
# Protocol definition
@runtime_checkable
class IAgent(Protocol):
    name: str  # MUST be attribute, not method
    description: str
    async def process_message(self, message: str) -> Any: ...

# ✅ Correct implementation
class MyAgent:
    name = "my_agent"  # Attribute, not @property
    description = "..."

    async def process_message(self, message):
        return "response"

# ❌ Wrong: Using @property
class MyAgent:
    @property  # DON'T USE @property with Protocol
    def name(self):
        return "my_agent"
```

### Issue: Database connection pool exhausted

**Cause**: Not properly closing database sessions

**Solution**:
```python
# ✅ Correct: Always use async context manager
async with db.session() as session:
    result = await session.execute(query)
    return result.scalars().all()
# Session closed automatically when exiting context

# ❌ Wrong: Not closing
session = db.session()
result = await session.execute(query)
# Session never closed, connection remains in pool
```

### Issue: Events not being processed

**Cause**: Worker not running, or event not properly emitted

**Solution**:
```bash
# 1. Verify worker is running
ps aux | grep arq

# 2. Check if event_manager is initialized
# In app/pc/main.py:
from core.events import event_manager
event_manager.initialize()  # MUST call this

# 3. Verify event channel matches listener
# Emit: channel="analytics"
# Listen: async def listen_analytics()

# 4. Check Redis connectivity
redis-cli ping  # Should return PONG
```

### Issue: LLM fallback not triggering

**Cause**: Primary provider not actually failing, or wrong exception handling

**Solution**:
```python
# ✅ Correct fallback implementation
async def call_llm(prompt):
    try:
        # Try primary
        response = await openai_client.chat.completions.create(...)
        return response.choices[0].message.content
    except (OpenAIError, RateLimitError, TimeoutError) as e:
        logger.warning(f"OpenAI failed: {e}, trying fallback")

        try:
            # Try fallback
            gemini = GenerativeModel("gemini-pro")
            response = await gemini.generate_content_async(prompt)
            return response.text
        except Exception as fallback_e:
            logger.error(f"All LLM providers failed: {fallback_e}")
            raise
```

---

## Quick Reference

### Common Commands

```bash
# Development
docker compose up -d                    # Start all services
docker compose down                     # Stop all services
python -m uvicorn app.pc.main:app --reload

# Testing
pytest tests/ -v                        # Run all tests
pytest tests/unit/ -v                   # Unit tests only
pytest --cov=app --cov=core tests/      # With coverage

# Database
alembic init migrations                 # Initialize migrations
alembic revision --autogenerate         # Create migration
alembic upgrade head                    # Apply migrations

# Workers
python -m arq app.pc.workers.main.worker_main --burst

# Verification
python scripts/verify_infra.py          # Check all services
python scripts/verify_phase3.py         # Verify Phase 3 features
```

### Useful File Locations

| Purpose | File |
|---------|------|
| Main app | `app/pc/main.py` |
| Settings | `app/pc/infrastructure/config.py` |
| Database | `app/pc/infrastructure/database.py` |
| Agent registry | `core/agents/registry.py` |
| Protocol definitions | `core/abstraction/interfaces.py` |
| Event system | `core/events.py` |
| Environment variables | `.env.example` |
| Docker setup | `docker-compose.yml` |
| Requirements | `requirements.txt` |

---

**Last Updated**: February 1, 2026
**Maintained by**: AI Development Team
**Version**: 1.0 (LTS)
