# ARCHITECTURAL DECISIONS

**Last Updated**: February 1, 2026  
**Purpose**: Document key design patterns, their rationale, and implementation references.

---

## TABLE OF CONTENTS

1. [Decision 1: LLM Fallback Strategy](#decision-1-llm-fallback-strategy)
2. [Decision 2: Core-Client Separation](#decision-2-core-client-separation)
3. [Decision 3: ARQ Priority Queues](#decision-3-arq-priority-queues)
4. [Decision 4: Postgres Checkpointer](#decision-4-postgres-checkpointer)
5. [Decision 5: Event-Driven Analytics](#decision-5-event-driven-analytics)
6. [Decision 6: LangGraph Supervisor Pattern](#decision-6-langgraph-supervisor-pattern)
7. [Decision 7: Protocol-Based Interfaces](#decision-7-protocol-based-interfaces)
8. [Decision 8: Multi-Database Strategy](#decision-8-multi-database-strategy)

---

## DECISION 1: LLM Fallback Strategy

### Context

LLM APIs can fail due to:
- Rate limiting (429 errors)
- Timeouts (slow responses)
- Service outages
- API key issues

A single point of failure for LLMs would cause system-wide outages.

### Decision

**Always implement at least 2 LLM providers in fallback cascade**:
1. Primary provider (OpenAI GPT-4o-mini for speed/cost)
2. Fallback provider (Google Gemini for resilience)
3. Optional: Secondary fallback (Claude Haiku)

### Implementation

**File**: [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) (Lines 102-133)

```python
async def _call_llm(self, prompt: str, model: str, fallback: str) -> str:
    # Try Primary (OpenAI)
    if openai_client:
        try:
            response = await openai_client.chat.completions.create(...)
            return response.choices[0].message.content
        except Exception as e:
            logger.warning(f"Primary model {model} failed: {e}")
    
    # Try Fallback (Gemini)
    if GEMINI_API_KEY:
        try:
            gemini_model = GenerativeModel(fallback)
            response = await gemini_model.generate_content_async(...)
            return response.text
        except Exception as e:
            logger.error(f"Fallback model {fallback} failed: {e}")
            raise
    
    raise Exception("No available LLM providers")
```

### Rationale

**Benefits**:
- ✅ **99.9% uptime target** - single provider failure doesn't block system
- ✅ **Cost optimization** - use cheaper fallback only when needed
- ✅ **Graceful degradation** - system continues functioning
- ✅ **Vendor lock-in avoidance** - not dependent on single provider

**Trade-offs**:
- ❌ Increased complexity (2+ API clients to manage)
- ❌ Response time variability (fallback may be slower)
- ❌ Potential quality differences between providers

**Alternatives Considered**:
1. **Single provider with retries** - rejected due to cascading failures
2. **Load balancing between providers** - rejected due to cost unpredictability
3. **Caching only** - insufficient for real-time conversations

### Usage Across System

- [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) - L1/L2/L3 analytics
- [app/pc/workers/summarizer.py](../../app/pc/workers/summarizer.py) - Context summarization
- [app/client/graph/agent.py](../../app/client/graph/agent.py) - Agent LLM calls (implicit via LangChain)

### Metrics

Track in Prometheus:
- `llm_calls_total{provider="openai|gemini", status="success|failure"}`
- `llm_fallback_triggered_total{from="openai", to="gemini"}`
- `llm_latency_seconds{provider="openai|gemini"}`

---

## DECISION 2: Core-Client Separation

### Context

Multi-tenant SaaS requires:
- Immutable platform code (cannot change for one client)
- Customizable business logic per client
- Scalable deployment model

### Decision

**Strict architectural boundary between Core Platform and Client Logic**:

```
core/                  ← Platform core (immutable)
├─ abstraction/       ← Interfaces
├─ engine/            ← LangGraph, supervisor
├─ agents/            ← Registry, base classes
└─ events/            ← Event manager

app/pc/                ← Platform core (immutable)
├─ infrastructure/    ← Database, cache, queue
├─ services/          ← Analytics, context, security
├─ workers/           ← Processing, ETL
└─ api/               ← Ingress endpoints

app/client/            ← Client logic (customizable per tenant)
├─ graph/             ← Custom agent definitions
├─ tools/             ← Business-specific tools
├─ rdb/               ← Custom database models
└─ vector/            ← Custom embeddings
```

### Implementation

**Import Rules** (enforced via code review):

| Source | Can Import From | Cannot Import From |
|--------|-----------------|-------------------|
| `core/` | Other `core/` modules | `app/` |
| `app/pc/` | `core/`, other `app/pc/` | `app/client/` |
| `app/client/` | `core/`, `app/pc/infrastructure`, `app/pc/services` | Other `app/client/` modules |

**Dependency Injection**:

```python
# WRONG: Direct import in core
from app.client.graph.restaurant.agent import RestaurantAgent  # ❌

# RIGHT: Registry + DI
from core.agents.registry import AgentRegistry
agent = AgentRegistry.get("restaurant_agent")  # ✅
```

**File**: [core/agents/registry.py](../../core/agents/registry.py)

```python
class AgentRegistry:
    _agents: Dict[str, IAgent] = {}
    
    @classmethod
    def register(cls, agent: IAgent):
        """Register agent from client code"""
        cls._agents[agent.name] = agent
    
    @classmethod
    def get(cls, name: str) -> Optional[IAgent]:
        """Core can lookup without knowing implementation"""
        return cls._agents.get(name)
```

### Rationale

**Benefits**:
- ✅ **Multi-tenancy ready** - deploy same core, different client folders
- ✅ **Version isolation** - update core without breaking clients
- ✅ **Independent development** - client teams don't need core access
- ✅ **Clear ownership** - platform team owns `core/` + `app/pc/`

**Trade-offs**:
- ❌ Requires discipline (import rules not enforced by tooling)
- ❌ Indirection via registry adds complexity
- ❌ Can't use IDE "go to definition" across boundary

**Alternatives Considered**:
1. **Monolithic architecture** - rejected, no multi-tenant path
2. **Microservices** - rejected, too much overhead for MVP
3. **Plugin system** - considered for Phase 7, deferred

### Deployment Model

**Production**:
```bash
# Immutable core image
docker pull platform:v2.1.0

# Volume-mount client configs
docker run -v /configs/client_a:/app/client platform:v2.1.0
docker run -v /configs/client_b:/app/client platform:v2.1.0
```

### Validation

```python
# Script to detect violations (run in CI):
import ast
import os

def check_imports(filepath):
    with open(filepath) as f:
        tree = ast.parse(f.read())
    
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if "app.client" in node.module:
                if filepath.startswith("core/") or filepath.startswith("app/pc/"):
                    raise Exception(f"Forbidden import in {filepath}: {node.module}")
```

---

## DECISION 3: ARQ Priority Queues

### Context

Different message types have different latency requirements:
- Real-time voice calls: < 200ms response time
- Normal messages: < 2s acceptable
- Analytics/ETL: can wait minutes

A single FIFO queue would cause head-of-line blocking.

### Decision

**Multi-priority queue system with ARQ** (Async Redis Queue):

| Queue | Priority | Max Wait | Use Case |
|-------|----------|----------|----------|
| `critical_queue` | 1 | 100ms | Voice calls, urgent escalations |
| `standard_queue` | 5 | 2s | Normal text messages |
| `background_queue` | 10 | 60s | Analytics, summarization, ETL |
| `scheduled_queue` | - | Cron-based | Daily jobs, reminders |
| `failed_queue` | - | Manual | Dead letter queue (3+ retries) |

### Implementation

**File**: [app/pc/workers/main.py](../../app/pc/workers/main.py)

```python
from arq import create_pool, cron
from arq.connections import RedisSettings

class WorkerSettings:
    functions = [
        func(process_message, name="process_message"),
        func(summarize_context, name="summarize_context"),
        func(analyze_l1, name="analyze_l1"),
        # ...
    ]
    
    redis_settings = RedisSettings(
        host=os.getenv("REDIS_HOST"),
        port=6379
    )
    
    # Queue configuration
    queue_name = "standard_queue"  # Default
    max_jobs = 20  # Worker pool size
    job_timeout = 30  # 30s default timeout
    
    # Retry configuration
    max_tries = 3
    retry_jobs = True
```

**Enqueue with Priority**:

```python
# High priority (critical_queue)
await redis.enqueue_job(
    "process_voice_call",
    audio_data,
    _queue_name="critical_queue"
)

# Normal priority (standard_queue)
await redis.enqueue_job(
    "process_message",
    payload,
    _queue_name="standard_queue"
)

# Background (background_queue)
await redis.enqueue_job(
    "analyze_l1",
    conversation_log,
    _queue_name="background_queue"
)
```

### Rationale

**Benefits**:
- ✅ **Latency guarantees** - critical messages bypass background jobs
- ✅ **Resource optimization** - different pool sizes per queue
- ✅ **Failure isolation** - background job failures don't block real-time
- ✅ **Cost efficiency** - scale workers independently per queue

**Trade-offs**:
- ❌ Queue depth monitoring complexity (5 queues vs 1)
- ❌ Worker pool management (separate processes per queue)
- ❌ Potential resource underutilization (idle workers in low-traffic queues)

**Alternatives Considered**:
1. **Single queue with priority field** - rejected, ARQ doesn't support native priorities
2. **BullMQ (Node.js)** - considered but rejected to stay Python-native
3. **Celery** - rejected due to higher operational complexity

### Monitoring

```python
# Prometheus metrics
queue_depth = Gauge("arq_queue_depth", "Jobs waiting", ["queue_name"])
queue_processing_time = Histogram("arq_processing_seconds", ["queue_name", "job_name"])
queue_failures = Counter("arq_job_failures_total", ["queue_name", "job_name"])
```

### Scaling Strategy

```yaml
# docker-compose.yml
services:
  worker_critical:
    image: platform:latest
    command: arq app.pc.workers.WorkerSettings --queue critical_queue
    replicas: 5  # More replicas for critical
  
  worker_standard:
    image: platform:latest
    command: arq app.pc.workers.WorkerSettings --queue standard_queue
    replicas: 20  # Highest volume
  
  worker_background:
    image: platform:latest
    command: arq app.pc.workers.WorkerSettings --queue background_queue
    replicas: 10
```

---

## DECISION 4: Postgres Checkpointer

### Context

LangGraph requires state persistence for:
- Multi-turn conversations (memory)
- Resumable workflows (crashes/restarts)
- Audit trail (compliance)

LangGraph's default in-memory checkpointer loses state on restart.

### Decision

**Use PostgreSQL for LangGraph state persistence** via custom `AsyncPostgresSaver`.

### Implementation

**File**: [core/engine/checkpoint/postgres_saver.py](../../core/engine/checkpoint/postgres_saver.py)

```python
from langgraph.checkpoint import BaseCheckpointSaver

class AsyncPostgresSaver(BaseCheckpointSaver):
    """
    Persists LangGraph state to Postgres for ACID guarantees.
    """
    async def put(self, config: RunnableConfig, checkpoint: Checkpoint):
        """Save checkpoint to database"""
        async with AsyncSession() as session:
            thread_id = config["configurable"]["thread_id"]
            
            await session.execute(
                insert(checkpoints).values(
                    thread_id=thread_id,
                    checkpoint_id=checkpoint.id,
                    state=json.dumps(checkpoint.state),
                    parent_id=checkpoint.parent_id,
                    created_at=datetime.utcnow()
                )
            )
            await session.commit()
    
    async def get(self, config: RunnableConfig) -> Optional[Checkpoint]:
        """Retrieve latest checkpoint"""
        async with AsyncSession() as session:
            result = await session.execute(
                select(checkpoints)
                .where(checkpoints.c.thread_id == config["configurable"]["thread_id"])
                .order_by(checkpoints.c.created_at.desc())
                .limit(1)
            )
            row = result.first()
            
            if row:
                return Checkpoint(
                    id=row.checkpoint_id,
                    state=json.loads(row.state),
                    parent_id=row.parent_id
                )
```

### Rationale

**Benefits**:
- ✅ **ACID guarantees** - transactions prevent partial state writes
- ✅ **Durability** - survives container restarts/crashes
- ✅ **Auditability** - full conversation history queryable
- ✅ **Scalability** - Postgres handles millions of conversations

**Trade-offs**:
- ❌ Latency overhead (~10-20ms per checkpoint save)
- ❌ Storage costs (each message turn = 1 checkpoint)
- ❌ Requires Postgres maintenance (backups, vacuuming)

**Alternatives Considered**:
1. **Redis checkpointer** - rejected, not durable (AOF not guaranteed)
2. **S3 checkpointer** - rejected, too slow (100-300ms latency)
3. **In-memory only** - rejected, loses state on restart

### Performance Optimization

```python
# Connection pooling
engine = create_async_engine(
    DATABASE_URL,
    pool_size=20,           # 20 connections
    max_overflow=10,        # Up to 30 total
    pool_pre_ping=True      # Health checks
)

# Batch writes (future optimization)
async def put_batch(self, checkpoints: List[Checkpoint]):
    """Save multiple checkpoints in one transaction"""
    async with AsyncSession() as session:
        await session.execute(
            insert(checkpoints),
            [checkpoint.dict() for checkpoint in checkpoints]
        )
        await session.commit()
```

### Data Retention

```python
# Cleanup old checkpoints (> 90 days)
async def cleanup_old_checkpoints():
    cutoff = datetime.utcnow() - timedelta(days=90)
    async with AsyncSession() as session:
        await session.execute(
            delete(checkpoints).where(checkpoints.c.created_at < cutoff)
        )
        await session.commit()

# Run daily via cron
cron_jobs = [cron(cleanup_old_checkpoints, hour=2, minute=0)]
```

---

## DECISION 5: Event-Driven Analytics

### Context

Analytics processing should:
- Not block user-facing flows
- Trigger automatically (no manual calls)
- Handle failures gracefully
- Scale independently

Synchronous analytics calls would add 2-10s latency to responses.

### Decision

**Event-driven architecture with Redis Pub/Sub**:

```
[Worker] finishes processing
  │
  │ EventManager.emit("conversation.ended", data)
  ▼
[Redis Pub/Sub] events:conversation.ended
  │
  ├─> [Analytics L1 Subscriber] → Analyze + Store
  ├─> [Notification Subscriber] → Send summary to user
  ├─> [Audit Subscriber] → Log to compliance DB
  └─> [ML Pipeline Subscriber] → Training data
```

### Implementation

**File**: [core/events.py](../../core/events.py)

```python
class EventManager:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
    
    async def emit(self, event_name: str, data: dict):
        """Publish event to Redis Pub/Sub"""
        channel = f"events:{event_name}"
        await self.redis.publish(channel, json.dumps(data))
    
    async def subscribe(self, event_name: str, callback: Callable):
        """Subscribe to event with callback"""
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(f"events:{event_name}")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                data = json.loads(message["data"])
                await callback(data)
```

**Usage**:

```python
# Emit in worker
event_manager = EventManager(ctx["redis"])
await event_manager.emit("conversation.ended", {
    "user_id": sender,
    "duration": elapsed_time,
    "log": conversation_log
})

# Subscribe in analytics worker
async def on_conversation_ended(data):
    analytics_service = AnalyticsService()
    await analytics_service.analyze_l1(data["user_id"], data["duration"], data["log"])

await event_manager.subscribe("conversation.ended", on_conversation_ended)
```

### Rationale

**Benefits**:
- ✅ **Decoupling** - workers don't need to know about analytics
- ✅ **Async processing** - analytics doesn't block response
- ✅ **Multiple subscribers** - one event triggers many actions
- ✅ **Failure isolation** - analytics failure doesn't fail conversation

**Trade-offs**:
- ❌ Eventual consistency (analytics lag 1-2s behind conversation)
- ❌ No guarantees (Redis Pub/Sub is fire-and-forget)
- ❌ Debugging complexity (distributed traces needed)

**Alternatives Considered**:
1. **Direct function calls** - rejected, adds latency
2. **Kafka** - overkill for current scale, considered for Phase 7
3. **RabbitMQ** - rejected, want to minimize infrastructure

### Event Catalog

| Event | Payload | Subscribers |
|-------|---------|-------------|
| `conversation.started` | user_id, channel, timestamp | Audit, ML pipeline |
| `intention.detected` | user_id, intention, confidence | Analytics L1, Routing |
| `data.extracted` | user_id, entities | Validation, Storage |
| `reservation.created` | user_id, table_id, datetime | Notifications, Calendar sync |
| `message.processed` | user_id, duration, tokens | Monitoring, Billing |
| `conversation.ended` | user_id, duration, log | Analytics L1, Summary |
| `error.occurred` | user_id, error, stack_trace | Alerting, Ops team |

### Monitoring

```python
# Track event metrics
event_published = Counter("events_published_total", ["event_name"])
event_subscribed = Counter("events_received_total", ["event_name", "subscriber"])
event_processing_time = Histogram("event_processing_seconds", ["event_name"])
```

---

## DECISION 6: LangGraph Supervisor Pattern

### Context

Multi-agent systems need:
- Intelligent routing between agents
- State management across turns
- Tool orchestration
- Fallback handling

### Decision

**Use LangGraph's Supervisor pattern** with LLM-based routing.

### Implementation

**File**: [core/engine/supervisor.py](../../core/engine/supervisor.py)

```python
def create_supervisor_chain(llm: ChatOpenAI):
    """
    Creates supervisor that routes between agents.
    """
    # Get available agents from registry
    options = ["FINISH"] + [agent.name for agent in AgentRegistry.list_agents()]
    
    # Define OpenAI function for routing
    function_def = {
        "name": "route",
        "description": "Select the next role.",
        "parameters": {
            "type": "object",
            "properties": {
                "next": {"enum": options}
            }
        }
    }
    
    # Prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a supervisor managing: {members}"),
        MessagesPlaceholder(variable_name="messages"),
        ("system", "Who should act next? Options: {options}")
    ])
    
    return (
        prompt
        | llm.bind_functions(functions=[function_def])
        | JsonOutputFunctionsParser()
    )
```

**State Graph**:

```python
from langgraph.graph import StateGraph

workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("supervisor", supervisor_chain)
workflow.add_node("restaurant_agent", restaurant_agent_node)
workflow.add_node("support_agent", support_agent_node)

# Add edges
workflow.add_edge(START, "supervisor")
workflow.add_conditional_edges(
    "supervisor",
    lambda x: x["next"],
    {
        "restaurant_agent": "restaurant_agent",
        "support_agent": "support_agent",
        "FINISH": END
    }
)
```

### Rationale

**Benefits**:
- ✅ **Intelligent routing** - LLM understands context, routes correctly
- ✅ **Extensible** - add agents by registering, no code changes
- ✅ **Debuggable** - state graph visualizable
- ✅ **Resumable** - checkpointer allows pausing/resuming

**Trade-offs**:
- ❌ LLM routing adds latency (~200-500ms per turn)
- ❌ Routing costs (1 LLM call per message)
- ❌ Non-deterministic (LLM may route incorrectly)

**Alternatives Considered**:
1. **Rule-based routing** - rejected, not flexible enough
2. **Intent classifier** - considered, may add in Phase 7
3. **Manual routing** - rejected, doesn't scale

### Optimization

**Intent caching** (future):
```python
# Cache intent for session
intent_cache = await redis.get(f"intent:{user_id}")
if intent_cache:
    # Skip supervisor, route directly
    agent = AgentRegistry.get(intent_cache)
else:
    # Use supervisor to determine intent
    routing = await supervisor_chain.invoke(messages)
    await redis.setex(f"intent:{user_id}", 3600, routing["next"])
```

---

## DECISION 7: Protocol-Based Interfaces

### Context

Python lacks formal interfaces. Need to:
- Define contracts for agents/tools
- Enable runtime type checking
- Support hot-swapping implementations

### Decision

**Use `typing.Protocol` for structural subtyping** (PEP 544).

### Implementation

**File**: [core/abstraction/interfaces.py](../../core/abstraction/interfaces.py)

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class IAgent(Protocol):
    """Protocol for all agents"""
    name: str
    description: str
    tools: List[ITool]
    
    async def process_message(
        self, 
        message: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> Any:
        ...

@runtime_checkable
class ITool(Protocol):
    """Protocol for all tools"""
    name: str
    description: str
    
    async def execute(self, **kwargs) -> Any:
        ...
```

**Usage**:

```python
# Any class matching structure is valid
class MyAgent:
    name = "my_agent"
    description = "Does XYZ"
    tools = []
    
    async def process_message(self, message, context=None):
        return "response"

# Runtime check
agent = MyAgent()
assert isinstance(agent, IAgent)  # ✅ True

# Registry accepts anything matching IAgent
AgentRegistry.register(agent)  # ✅ Works
```

### Rationale

**Benefits**:
- ✅ **Duck typing with safety** - structural, not nominal
- ✅ **No inheritance required** - any class can implement
- ✅ **Runtime validation** - `@runtime_checkable` enables `isinstance()`
- ✅ **IDE support** - type hints work correctly

**Trade-offs**:
- ❌ No compile-time enforcement (need mypy)
- ❌ Protocols are implicit (easy to miss)
- ❌ Runtime checks have small performance cost

**Alternatives Considered**:
1. **ABC (Abstract Base Classes)** - rejected, requires inheritance
2. **Pydantic models** - rejected, not for behavior contracts
3. **TypedDict** - rejected, for data structures only

### Type Checking

```bash
# Run mypy to enforce protocols
mypy core/ app/ --strict

# Example error:
# error: "MyAgent" does not implement "tools" attribute [protocol]
```

---

## DECISION 8: Multi-Database Strategy

### Context

Different data access patterns require different databases:
- Transactional data (reservations, users)
- Time-series data (logs, events)
- Vector embeddings (semantic search)
- Cache/session data

### Decision

**4-database strategy**:

| Database | Use Case | Retention | Query Pattern |
|----------|----------|-----------|---------------|
| **PostgreSQL** | Hot transactional data | 30 days | ACID, joins, complex queries |
| **ClickHouse** | Cold analytical data | 7 years | Aggregations, time-series |
| **Redis** | Cache, sessions, queues | 1-24 hours | Key-value, pub/sub |
| **Qdrant** | Vector embeddings | Forever | Semantic search, similarity |

### Implementation

**PostgreSQL** - [app/pc/infrastructure/database.py](../../app/pc/infrastructure/database.py):
```python
engine = create_async_engine(
    "postgresql+asyncpg://...",
    pool_size=20,
    echo=False
)
AsyncSession = sessionmaker(engine, class_=AsyncSession)
```

**ClickHouse** - [app/pc/infrastructure/analytics.py](../../app/pc/infrastructure/analytics.py):
```python
from aiochclient import ChClient

clickhouse = ChClient(
    url="http://clickhouse:8123",
    database="analytics"
)
```

**Redis** - [app/pc/infrastructure/cache.py](../../app/pc/infrastructure/cache.py):
```python
redis_client = Redis(
    host="redis",
    port=6379,
    decode_responses=True,
    max_connections=50
)
```

**Qdrant** - [app/pc/infrastructure/vector.py](../../app/pc/infrastructure/vector.py):
```python
from qdrant_client import AsyncQdrantClient

qdrant = AsyncQdrantClient(
    url="http://qdrant:6333"
)
```

### Data Flow

```
[User Message]
  │
  ├─> PostgreSQL (store conversation, reservation)
  │
  ├─> Redis (cache session, enqueue job)
  │
  ├─> Qdrant (search menu embeddings)
  │
  └─> [After 30 days] → ClickHouse (archive for analytics)
```

### Rationale

**Benefits**:
- ✅ **Optimized performance** - each DB for its strengths
- ✅ **Cost efficiency** - hot/cold data separation saves storage
- ✅ **Scalability** - scale DBs independently
- ✅ **Resilience** - failure isolation

**Trade-offs**:
- ❌ Operational complexity (4 DBs to monitor/backup)
- ❌ Data consistency challenges (eventual consistency)
- ❌ Higher infrastructure costs

**Alternatives Considered**:
1. **PostgreSQL only** - rejected, not optimized for analytics
2. **PostgreSQL + Redis** - rejected, no vector search
3. **All-in-one DB (MongoDB)** - rejected, not specialized enough

### Backup Strategy

```yaml
# Daily backups
Postgres:
  - Continuous WAL archiving to S3
  - Daily full backup at 01:00 AM
  - 30-day retention

ClickHouse:
  - Daily incremental backup at 02:00 AM
  - Monthly full backup
  - 7-year retention

Redis:
  - RDB snapshots every 15 minutes
  - AOF for durability
  - 7-day retention

Qdrant:
  - Weekly full snapshot
  - Persistent storage
  - No expiration
```

---

## SUMMARY TABLE

| Decision | Pattern | Trade-off | When to Revisit |
|----------|---------|-----------|-----------------|
| **1. LLM Fallback** | OpenAI → Gemini | Complexity vs uptime | Provider SLAs change |
| **2. Core-Client** | Strict separation | Indirection vs multi-tenancy | Phase 7 (microservices) |
| **3. ARQ Queues** | Multi-priority | Monitoring vs latency | Scale > 100K msg/day |
| **4. Postgres Checkpoint** | ACID persistence | Latency vs durability | Performance issues |
| **5. Event-Driven** | Pub/Sub | Consistency vs decoupling | Need guarantees |
| **6. Supervisor** | LLM routing | Cost vs intelligence | Routing errors > 5% |
| **7. Protocols** | Structural typing | Runtime vs compile-time | Python 3.12+ features |
| **8. Multi-DB** | Specialized stores | Ops complexity vs performance | Single DB can handle all |

---

## RELATED DOCUMENTS

- **Implementation Status**: [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md)
- **Component Map**: [COMPONENT_MAP.md](./COMPONENT_MAP.md)
- **Integration Guide**: [INTEGRATION_GUIDE.md](./INTEGRATION_GUIDE.md)
- **Pending Work**: [PENDING_WORK.md](./PENDING_WORK.md)
- **Diagrams Comparison**: [DIAGRAMS_COMPARISON.md](./DIAGRAMS_COMPARISON.md)

---

**Change Log**:
- 2026-02-01: Initial architectural decisions documented
- Future: Add decisions for Phase 7 (WebSocket, multi-region, etc.)
