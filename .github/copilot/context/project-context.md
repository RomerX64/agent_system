# Project Context - Intelligent Agent System
## Complete Project Overview & Architecture Reference

**Last Updated**: February 1, 2026
**Project Status**: Phase 3 - Advanced Features (85% complete)
**Team Size**: Solo (1 developer)
**Deployment**: Docker Compose (local) → Kubernetes (planned)

---

## 1. Project Purpose & Vision

### Mission Statement
Build a **production-grade multi-client messaging platform** powered by autonomous AI agents, capable of handling thousands of concurrent conversations with complete observability, advanced context management, and modular business logic.

### Problem Being Solved
- **Scale**: WhatsApp/Telegram bots typically handle 10-100 messages/second. This system targets **10,000 req/min** with burst protection
- **Context Management**: LLM context windows are expensive. Use adaptive memory strategies to optimize token usage
- **Multi-Tenancy**: Support multiple clients (restaurants, support teams) without crosstalk or security issues
- **Observability**: Complete trace from webhook → LLM → response for debugging and analytics
- **Business Logic Isolation**: Separate core infrastructure (immutable) from client-specific logic (replaceable)

### Key Differentiators
- ✅ **Event-driven architecture** - not polling or webhooks only
- ✅ **Protocol-based interfaces** - loose coupling, easy testing
- ✅ **Multi-agent orchestration** - agents as specialized functions, not monolithic bots
- ✅ **LLM resilience** - automatic fallback to secondary providers
- ✅ **Token-aware** - different context strategies based on conversation type

---

## 2. System Architecture (8-Layer Model)

```
┌─────────────────────────────────────────────────────────────────┐
│ LAYER 8: Security Perimeter (Ingress Protection)               │
│ - Rate limiting (100 req/sec per user)                         │
│ - CORS & Origin validation                                     │
│ - JWT authentication                                           │
│ - Input sanitization                                           │
│ - Burst protection (10k req/min through buffer)                │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 7: Channels (Unified Webhook Ingress)                    │
│ - WhatsApp webhook: POST /api/v1/ingress/whatsapp             │
│ - Telegram webhook: POST /api/v1/ingress/telegram             │
│ - Voice/Twilio: POST /api/v1/ingress/voice                    │
│ - Generic HTTP: POST /api/v1/messages/process                 │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 6: Message Queue System (ARQ - Async Redis Queue)        │
│ - Critical queue (responses expected in <5 sec)               │
│ - Standard queue (can wait 5-30 sec)                          │
│ - Background queue (analytics, summaries, archival)           │
│ - Max retries: 3, exponential backoff                         │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 5: Context Engine (Memory & Token Optimization)          │
│ - Full strategy: Send entire history (small convos)           │
│ - Summary strategy: Summarize old messages (cost optimization) │
│ - Aggressive strategy: Last N messages only (budget constrained) │
│ - Window strategy: Time-based sliding window                  │
│ - Token counting via tiktoken (accurate cost prediction)      │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 4: Multi-Agent Orchestration (LangGraph Supervisor)      │
│ - Detector Agent: Classify intent from user input            │
│ - Extractor Agent: Pull entities (dates, times, numbers)     │
│ - Orchestrator Agent: Plan multi-step workflows              │
│ - Generator Agent: Create human-like response                │
│ - Supervisor: Route between agents based on intent           │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 3: Agent & Tool Execution (LangChain)                   │
│ - Tool calling: Agents can invoke business tools             │
│ - Structured output: Tools return JSON, not strings          │
│ - Error recovery: Failed tools → fallback response           │
│ - Token tracking: Count tokens at each step                  │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 2: Analytics Pipeline (L1/L2/L3 Engines)                │
│ - L1 (Real-time): Counters, histograms (1 sec latency)       │
│ - L2 (Quality): Message quality, intent accuracy (30 sec)    │
│ - L3 (Patterns): ML models, trend detection (1 hour batch)   │
│ - Event-driven: Triggered by CONVERSATION_ENDED events      │
├─────────────────────────────────────────────────────────────────┤
│ LAYER 1: Data & Persistence (Hot/Warm/Cold Storage)           │
│ - PostgreSQL (HOT): Active conversations, user profiles       │
│ - Redis (CACHE): Session data, rate limit counters          │
│ - ClickHouse (WARM): Analytics, time-series metrics         │
│ - Qdrant (VECTOR): RAG embeddings for semantic search        │
│ - MinIO/S3 (COLD): Archive conversations, old data           │
└─────────────────────────────────────────────────────────────────┘
```

### Data Flow Example: Restaurant Reservation

```
1. User sends WhatsApp: "Book me a table for 4 tomorrow at 7pm"

2. LAYER 8 (Security): Validate signature, check rate limits
   ✓ Valid signature ✓ Under rate limit → Continue

3. LAYER 7 (Channel): Parse WhatsApp webhook
   {
     "messages": [{
       "from": "1234567890",
       "body": "Book me a table for 4 tomorrow at 7pm",
       "timestamp": 1704067200
     }]
   }

4. LAYER 6 (Queue): Enqueue to critical_queue
   Job: process_message
   Payload: {message_id, sender_id, content, channel_type, metadata}

5. LAYER 6 (Worker picks up): process_message(ctx, payload)
   - Create message entry in PostgreSQL
   - Emit MESSAGE_RECEIVED event
   - Continue to next layer

6. LAYER 5 (Context): Load user's chat history
   - Query PostgreSQL for last 10 messages
   - Calculate tokens (1200 tokens)
   - Decide strategy: Full history (enough budget)
   - Build context dict with chat_history

7. LAYER 4 (Supervisor): Route to best agent
   - Intent detected: RESERVATION
   - Route to RestaurantAgent

8. LAYER 3 (LangChain): Agent processes with tools
   - LLM reads: system prompt + history + user message
   - LLM decides: Need to use CheckAvailability tool first
   - Call CheckAvailability(date="2024-01-02", party_size=4, time="19:00")
   - Tool returns: [{table_id: 5, capacity: 4, quality: "premium"}]
   - LLM decides: Need to confirm with user
   - Response: "I found a premium table for 4 tomorrow at 7pm. Shall I book it?"

9. LAYER 2 (Analytics): Emit analytics events
   - CONVERSATION_ENDED event with duration, success, message_count
   - L1 worker processes: +1 to "reservations_attempted" counter
   - L2 worker: Quality check on response
   - L3 worker (batch): Pattern analysis

10. LAYER 1 (Storage): Persist and archive
    - Save conversation to PostgreSQL
    - Cache user preferences in Redis
    - Log to ClickHouse (analytics)
    - Embed conversation in Qdrant (RAG training)

11. Response sent back: Send WhatsApp reply
    "I found a premium table for 4 tomorrow at 7pm. Shall I book it?"
```

---

## 3. Core Components

### 3.1 Platform Core (app/pc) - IMMUTABLE INFRASTRUCTURE

**Directory**: `app/pc/`
**Owner**: Core team (immutable)
**Responsibility**: Infrastructure, orchestration, observability

#### API Layer (app/pc/api/v1/)
- **ingress/router.py**: Webhook endpoints (WhatsApp, Telegram, Twilio)
- **messages/router.py**: REST API for message processing
- **health/router.py**: Health checks and readiness probes
- **Responsibility**: Validate, parse, enqueue incoming requests

#### Infrastructure (app/pc/infrastructure/)
- **config.py**: Environment variables and settings (Pydantic)
- **database.py**: PostgreSQL AsyncSession and ORM models
- **cache/redis.py**: Redis client for caching, rate limiting, queues
- **vector/qdrant.py**: Qdrant vector database for RAG
- **analytics.py**: ClickHouse connection for time-series data
- **monitoring.py**: Prometheus metrics setup
- **logging_config.py**: structlog configuration for JSON logging
- **Responsibility**: Database, cache, and service connections

#### Services (app/pc/services/)
- **queue/**: ARQ queue management (connection pool, task definitions)
- **context/strategies.py**: Memory strategies (Full, Summary, Aggressive, Window)
- **context/manager.py**: Context lifecycle and token management
- **security/**: Rate limiting, authentication, input validation
- **analytics_service.py**: L1/L2/L3 analytics engines
- **etl_service.py**: Data pipeline and archival
- **Responsibility**: Core business logic and orchestration

#### Workers (app/pc/workers/)
- **processing.py**: `process_message` task - main message handler
- **analytics.py**: L1, L2, L3 analytics tasks
- **summarizer.py**: Context summarization for memory optimization
- **Responsibility**: Async task execution

### 3.2 Client Logic (app/client) - REPLACEABLE BUSINESS

**Directory**: `app/client/`
**Owner**: Client team (can be replaced)
**Responsibility**: Business logic, agents, tools

#### Agents (app/client/graph/)
- **agent.py**: RestaurantAgent implementation
- **Restaurant-specific logic**: Menu, reservations, cancellations
- **Responsibility**: Agent definition and business workflows

#### Tools (app/client/tools/)
- **reservation_tools.py**:
  - `CheckAvailability`: Query available tables
  - `CreateReservation`: Book a table
  - `GetMyReservations`: List user's bookings
  - `CancelReservation`: Cancel booking
- **Responsibility**: Business tool implementation

#### Models (app/client/rdb/)
- **models.py**: SQLAlchemy ORM models
  - `Restaurant`
  - `Table`
  - `Reservation`
  - `Customer`
- **Responsibility**: Client-specific database schema

### 3.3 Core Engine (core/) - IMMUTABLE FRAMEWORK

**Directory**: `core/`
**Owner**: Framework team (versioned)
**Responsibility**: Protocols, patterns, core processing

#### Abstraction (core/abstraction/)
- **interfaces.py**: Protocol definitions
  - `IAgent`: What all agents must implement
  - `ITool`: What all tools must implement
  - `IMemory`: What all memory backends must implement
  - `IEventPublisher`: What event systems must implement
- **Responsibility**: Define contracts without implementation

#### Agents (core/agents/)
- **registry.py**:
  - `AgentRegistry`: Global agent registry (singleton)
  - `BaseAgent`: Base class for all agents
  - Methods: register(), get(), list_agents()
- **Responsibility**: Agent lifecycle management

#### Engine (core/engine/)
- **supervisor.py**: Routes messages to best agent
- **graph.py**: LangGraph integration
- **checkpoint.py**: State persistence for long-running workflows
- **Responsibility**: Multi-agent orchestration

#### Events (core/events.py)
- **EventManager**: Global event publisher
- **EventTypes**: Message, conversation, error, analytics events
- **Channels**: analytics, errors, webhooks
- **Responsibility**: Event emission and publishing

#### Processing (core/processing/)
- **processor.py**: MessageProcessor - core message handling
- **Responsibility**: Orchestrate layers 5-3 (context → agents → tools)

---

## 4. Technology Stack

### Language & Frameworks
- **Python 3.11+**: Type-safe, async/await support
- **FastAPI**: Modern async web framework, auto OpenAPI docs
- **Pydantic v2**: Data validation, settings management
- **SQLAlchemy 2.0**: Async-first ORM

### AI & LLM
- **LangChain**: LLM orchestration, chains, agents
- **LangGraph**: Agent state graphs (multi-agent workflows)
- **OpenAI GPT-4o-mini**: Primary LLM (~$0.15/1M input, fast)
- **Google Gemini**: Fallback LLM (resilience)

### Data & Storage
- **PostgreSQL 14+**: Transactional data (conversations, users)
- **Redis 7+**: Caching, rate limiting, job queue
- **ClickHouse**: Columnar analytics database (events, metrics)
- **Qdrant**: Vector DB for semantic search (RAG)
- **MinIO**: S3-compatible cold storage

### Infrastructure & DevOps
- **Docker Compose**: Local development
- **ARQ**: Async job queue (Redis-backed)
- **Prometheus**: Metrics collection
- **Grafana**: Dashboards and alerting
- **structlog**: Structured JSON logging

### Quality & Testing
- **pytest**: Test framework
- **pytest-asyncio**: Async test support
- **pytest-mock**: Mocking and patches
- **Docker Compose**: Full stack testing

---

## 5. Development Phases

### ✅ Phase 1: Foundation (100% - Complete)
- Docker Compose orchestration
- PostgreSQL, Redis, ClickHouse, Qdrant setup
- Structured logging with structlog
- Prometheus metrics infrastructure
- **Status**: Production-ready

### 🟡 Phase 2: Ingress & Context (75% - Mostly Complete)
- WhatsApp webhook ingress
- Message validation and rate limiting
- Context management (4 strategies)
- **Status**: Core features done, refinements pending

### 🟡 Phase 3: Multi-Agent & Analytics (85% - In Progress)
- Multi-agent orchestration (4 specialized agents)
- LangGraph supervisor
- Analytics L1/L2/L3 engines
- ETL pipeline for data archival
- **Status**: Main features implemented, needs optimization

### ⚪ Phase 4: Channels Integration (Not Started - Future)
- Telegram bot support
- Twilio SMS/Voice
- Instagram DM
- Custom webhook support

### ⚪ Phase 5: Advanced RAG (Not Started - Future)
- Document ingestion pipeline
- Semantic search optimization
- Fine-tuning infrastructure
- Knowledge base versioning

### ⚪ Phase 6: Scaling & Deployment (Not Started - Future)
- Kubernetes deployment
- Horizontal scaling
- Load balancing
- Multi-region setup

---

## 6. Key Patterns & Design Decisions

### Pattern 1: Layered Architecture with Core-Client Separation
**Principle**: Separate immutable core infrastructure from client business logic

**Benefits**:
- Client logic can change without touching core
- Multiple clients can run on same infrastructure
- Easy to test (mock core, focus on client)
- Clear boundaries between infrastructure and business logic

**Implementation**:
```
app/pc/     ← Platform Core (Infrastructure, APIs, Workers, Services)
app/client/ ← Client Logic (Agents, Tools, Business Models)
core/       ← Core Framework (Protocols, Registry, Events, Processing)
```

### Pattern 2: Protocol-Based Interfaces
**Principle**: Use typing.Protocol for contracts, not inheritance

**Benefits**:
- Loose coupling (implementations don't inherit)
- Easy duck typing and testing (mock anything)
- Multiple implementations per interface
- No diamond inheritance problems

**Example**:
```python
@runtime_checkable
class IAgent(Protocol):
    name: str
    async def process_message(self, message: str) -> str: ...

# Implementation (NO inheritance!)
class MyAgent:
    name = "my_agent"
    async def process_message(self, message):
        return "response"
```

### Pattern 3: Agent Registry
**Principle**: All agents self-register on startup

**Benefits**:
- Centralized agent discovery
- Supervisor can route dynamically
- Easy to add/remove agents
- No hardcoded agent names in core

**Implementation**:
```python
class RestaurantAgent(BaseAgent):
    def __init__(self):
        AgentRegistry.register(self)

# Later: agent = AgentRegistry.get("restaurant_agent")
```

### Pattern 4: Event-Driven Analytics
**Principle**: Emit events for all significant operations

**Benefits**:
- Non-intrusive observability
- Multiple subscribers can listen
- Easy to add new analytics without changing code
- Complete audit trail

**Implementation**:
```python
await event_manager.publish(
    channel="analytics",
    event_type=EventTypes.CONVERSATION_ENDED,
    data={...}
)
```

### Pattern 5: Async-First
**Principle**: All I/O must be async

**Benefits**:
- Handles 10,000 req/min efficiently
- No blocking operations
- Better resource utilization

**Implementation**:
```python
async with db.session() as session:
    result = await session.execute(query)
```

---

## 7. Critical Paths & Flows

### Flow 1: Incoming Message Processing
```
Webhook → Validation → Queue → Worker → Context → Agent → LLM → Tools → Response → Queue → Send
```

### Flow 2: Analytics Generation
```
Event Emitted → L1 Engine (counters) → L2 Engine (quality) → L3 Engine (patterns) → ClickHouse
```

### Flow 3: Context Management
```
Load From DB → Count Tokens → Select Strategy → Optimize → Cache in Redis → Inject to LLM
```

### Flow 4: Agent Routing
```
Message → Detector Agent (intent) → Supervisor Routes → Best Agent → Execute → Response
```

---

## 8. Configuration & Environment

### Environment Variables (.env)
```
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/agent_db

# Cache
REDIS_URL=redis://localhost:6379/0

# Analytics
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=8123

# Vector DB
QDRANT_URL=http://localhost:6333

# LLM
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
GEMINI_API_KEY=...

# External APIs
WHATSAPP_BUSINESS_PHONE_ID=...
WHATSAPP_BUSINESS_ACCOUNT_ID=...
TELEGRAM_BOT_TOKEN=...

# Feature Flags
ENABLE_ANALYTICS_L2=true
ENABLE_ANALYTICS_L3=false  # Expensive, only on schedule
CONTEXT_STRATEGY=full      # or summary, aggressive, window

# Limits
MAX_CONTEXT_TOKENS=4000
MAX_MESSAGE_LENGTH=4096
RATE_LIMIT_PER_USER=100
```

---

## 9. Dependencies & Versions

### Critical Dependencies
- **fastapi** (0.109.2): Web framework
- **sqlalchemy[asyncio]** (2.0.27): ORM
- **pydantic** (2.6.1): Validation
- **langchain** (0.1.9): LLM orchestration
- **langgraph** (0.0.18): Agent graphs
- **redis** (5.0.1): Caching and queues
- **arq** (0.25.0+): Async job queue
- **qdrant-client** (1.7.3+): Vector DB
- **aiochclient** (2.5.1+): ClickHouse client

### See requirements.txt for complete list

---

## 10. Areas Requiring Attention

### High Priority (P0)
1. **Context strategy optimization**: Benchmark token counting
2. **Error recovery**: Better fallback mechanisms
3. **Rate limiting**: Fine-tune per-user and global limits
4. **Agent routing**: Improve intent detection accuracy

### Medium Priority (P1)
1. **Multi-client isolation**: Add tenant context to all operations
2. **Audit logging**: Complete trace for compliance
3. **Database migrations**: Implement Alembic for schema versioning
4. **Performance tuning**: Profile and optimize hot paths

### Low Priority (P2)
1. **Additional channel support**: Telegram, Twilio, Instagram
2. **Advanced RAG**: Fine-tuning, document ingestion
3. **Kubernetes deployment**: Container orchestration
4. **GraphQL API**: Alternative to REST

---

## 11. How to Extend

### Adding a New Agent
1. Create in `app/client/graph/new_agent.py`
2. Inherit from `BaseAgent`
3. Implement `process_message()`
4. Call `AgentRegistry.register(self)` in `__init__`
5. Import in `app/client/graph/__init__.py`

### Adding a New Tool
1. Create in `app/client/tools/new_tools.py`
2. Implement `ITool` protocol
3. Define `name`, `description`, `async def execute()`
4. Add to agent's `tools` list

### Adding a New Event Type
1. Add to `EventTypes` enum in `core/events.py`
2. Emit in appropriate handler
3. Add subscriber in relevant worker

### Adding a New Storage Backend
1. Implement `IMemory` protocol in `core/abstraction/interfaces.py`
2. Create implementation in `app/pc/infrastructure/`
3. Register in config
4. Update `context/manager.py` to use

---

## 12. Troubleshooting Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Agent not found | Not imported/registered | Import in `app/client/graph/__init__.py` |
| Async errors | Sync code in async context | Use `await` and `async with` consistently |
| Token limit exceeded | Context too large | Switch to `summary` strategy |
| Rate limit hit | Too many requests from user | Check `RATE_LIMIT_PER_USER` config |
| LLM timeout | Primary provider slow | Fallback to Gemini should trigger |
| Database connection pool exhausted | Not closing sessions | Use `async with session()` |
| Events not processed | Worker not running | `python -m arq app.pc.workers.main.worker_main` |

---

**Version**: 1.0
**Last Updated**: February 1, 2026
**Status**: Production Phase 3 (85% complete)
