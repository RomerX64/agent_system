# COMPONENT MAP

**Last Updated**: February 1, 2026  
**Purpose**: Technical index of all components by architectural layer with file locations, dependencies, and cross-references.

---

## TABLE OF CONTENTS

1. [Components by Architectural Layer](#components-by-architectural-layer)
2. [Dependency Matrix](#dependency-matrix)
3. [Interface/Protocol Catalog](#interfaceprotocol-catalog)
4. [Worker Registry](#worker-registry)
5. [Database Models Index](#database-models-index)
6. [Quick Reference: Where to Find Things](#quick-reference-where-to-find-things)

---

## COMPONENTS BY ARCHITECTURAL LAYER

### Layer 1: Channels & Ingress

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **Generic Ingress API** | [app/pc/api/v1/ingress/router.py](../../app/pc/api/v1/ingress/router.py) | fastapi, schemas, producer, logging | ✅ | Channel-agnostic message reception |
| **Unified Schema** | [app/pc/api/v1/ingress/schemas.py](../../app/pc/api/v1/ingress/schemas.py) | pydantic | ✅ | IncomingMessage validation |
| **Rate Limiter** | [app/pc/services/security/](../../app/pc/services/security/) | fastapi-limiter, redis | ✅ | Request throttling |
| **STT Strategy** | [app/pc/services/stt/strategy.py](../../app/pc/services/stt/strategy.py) | openai (Whisper) | ✅ | Speech-to-text abstraction |
| **WhatsApp Client** | app/pc/infrastructure/external/whatsapp.py | requests/httpx, Meta API | ❌ | **MISSING** |
| **WebSocket Handler** | app/pc/api/v1/websocket/router.py | websockets, fastapi | ❌ | **MISSING** |

**Key Files**:
- Entry Point: [app/pc/api/v1/ingress/router.py](../../app/pc/api/v1/ingress/router.py) (Lines 10-36)
- Schema: [app/pc/api/v1/ingress/schemas.py](../../app/pc/api/v1/ingress/schemas.py)

---

### Layer 2: Security Perimeter

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **Input Validation** | [app/pc/api/v1/ingress/schemas.py](../../app/pc/api/v1/ingress/schemas.py) | pydantic | ✅ | JSON schema enforcement |
| **Rate Limiting** | [app/pc/services/security/](../../app/pc/services/security/) | fastapi-limiter, redis | ✅ | DDoS protection |
| **Authentication** | [app/pc/services/auth/](../../app/pc/services/auth/) | pyjwt, passlib | 🟡 | Basic structure, incomplete |
| **HMAC Validator** | app/pc/services/security/hmac_validator.py | hmac, hashlib | ❌ | **MISSING** |
| **RBAC** | N/A | TBD | ❌ | **NOT STARTED** |

**Key Files**:
- Security Services: [app/pc/services/security/](../../app/pc/services/security/)
- Auth Services: [app/pc/services/auth/](../../app/pc/services/auth/)

---

### Layer 3: Context Management

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **Token Counter** | [app/pc/services/context/token_counter.py](../../app/pc/services/context/token_counter.py) | tiktoken | ✅ | Calculate message tokens |
| **Context Optimizer** | [app/pc/services/context/context_optimizer.py](../../app/pc/services/context/context_optimizer.py) | strategies | 🟡 | Strategy pattern controller |
| **Full Context Strategy** | [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) | - | ✅ | < 4K tokens, no compression |
| **Sliding Window Strategy** | [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) | - | ✅ | > 16K tokens, keep last 3 |
| **Progressive Summary** | [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) | summarizer | ❌ | 4-8K tokens, **COMMENTED OUT** |
| **Aggressive Summary** | [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) | summarizer | ❌ | 8-16K tokens, **COMMENTED OUT** |

**Key Files**:
- Token Counter: [app/pc/services/context/token_counter.py](../../app/pc/services/context/token_counter.py)
- Strategies: [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) (Lines 1-150)
- Optimizer: [app/pc/services/context/context_optimizer.py](../../app/pc/services/context/context_optimizer.py)

---

### Layer 4: Queue System (ARQ)

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **ARQ Redis Pool** | [app/pc/infrastructure/queue.py](../../app/pc/infrastructure/queue.py) | arq, redis | ✅ | Connection pool manager |
| **Queue Producer** | [app/pc/services/queue/producer.py](../../app/pc/services/queue/producer.py) | arq | ✅ | enqueue_job() wrapper |
| **Critical Queue** | [app/pc/workers/main.py](../../app/pc/workers/main.py) | arq | ✅ | Priority 1, 100ms max wait |
| **Standard Queue** | [app/pc/workers/main.py](../../app/pc/workers/main.py) | arq | ✅ | Priority 5, 2s max wait |
| **Background Queue** | [app/pc/workers/main.py](../../app/pc/workers/main.py) | arq | ✅ | Priority 10, 60s max wait |
| **Scheduled Queue** | N/A | arq delayed jobs | 🟡 | Cron tasks, partial impl |
| **Failed Queue (DLQ)** | N/A | arq | 🟡 | Exists but no consumer |

**Key Files**:
- Queue Infrastructure: [app/pc/infrastructure/queue.py](../../app/pc/infrastructure/queue.py)
- Producer: [app/pc/services/queue/producer.py](../../app/pc/services/queue/producer.py)
- Worker Definitions: [app/pc/workers/main.py](../../app/pc/workers/main.py)

---

### Layer 5: Workers

| Component | Location | Queue | Timeout | Status | Purpose |
|-----------|----------|-------|---------|--------|---------|
| **Processing Worker** | [app/pc/workers/processing.py](../../app/pc/workers/processing.py) | standard | 30s | ✅ | Main message processor |
| **Summarizer Worker** | [app/pc/workers/summarizer.py](../../app/pc/workers/summarizer.py) | background | 45s | ✅ | Context summarization |
| **Analytics L1 Worker** | [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py) | background | 10s | 🟡 | Exists but not auto-triggered |
| **Analytics L2 Worker** | [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py) | background | 30s | 🟡 | Exists but not auto-triggered |
| **Analytics L3 Worker** | [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py) | scheduled | 300s | 🟡 | Exists but not scheduled |
| **ETL Worker** | [app/pc/workers/etl.py](../../app/pc/workers/etl.py) | scheduled | TBD | ❌ | Placeholder only |
| **Outbound Worker** | app/pc/workers/outbound.py | critical | 15s | ❌ | **MISSING** |
| **Auto-Improvement Worker** | N/A | scheduled | TBD | ❌ | **NOT STARTED** |
| **DLQ Consumer** | app/pc/workers/dlq_handler.py | failed | 60s | ❌ | **MISSING** |

**Key Files**:
- Processing: [app/pc/workers/processing.py](../../app/pc/workers/processing.py)
- Summarizer: [app/pc/workers/summarizer.py](../../app/pc/workers/summarizer.py)
- Analytics: [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py)

---

### Layer 6: Core Engine

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **LangGraph Supervisor** | [core/engine/supervisor.py](../../core/engine/supervisor.py) | langchain, registry | ✅ | Multi-agent orchestration |
| **State Graph Builder** | [core/engine/graph.py](../../core/engine/graph.py) | langgraph | ✅ | Graph construction |
| **Postgres Checkpointer** | [core/engine/checkpoint/postgres_saver.py](../../core/engine/checkpoint/postgres_saver.py) | sqlalchemy, asyncpg | ✅ | ACID state persistence |
| **Agent Registry** | [core/agents/registry.py](../../core/agents/registry.py) | interfaces | ✅ | Dynamic agent discovery |
| **Event Manager** | [core/events.py](../../core/events.py) | redis | ✅ | Pub/Sub event bus |
| **Message Processor** | [core/processing/processor.py](../../core/processing/processor.py) | - | ✅ | Core processing logic |
| **Protocol Interfaces** | [core/abstraction/interfaces.py](../../core/abstraction/interfaces.py) | typing.Protocol | ✅ | IAgent, ITool, IMemory |

**Key Files**:
- Supervisor: [core/engine/supervisor.py](../../core/engine/supervisor.py) (Lines 1-100)
- Registry: [core/agents/registry.py](../../core/agents/registry.py)
- Interfaces: [core/abstraction/interfaces.py](../../core/abstraction/interfaces.py)
- Events: [core/events.py](../../core/events.py)
- Checkpointer: [core/engine/checkpoint/postgres_saver.py](../../core/engine/checkpoint/postgres_saver.py)

---

### Layer 7: Agents & Tools

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **Restaurant Agent** | [app/client/graph/restaurant/main.py](../../app/client/graph/restaurant/main.py) | langchain, tools | ✅ | Reference implementation |
| **Check Availability Tool** | [app/client/tools/check_availability.py](../../app/client/tools/check_availability.py) | sqlalchemy, models | ✅ | Query table availability |
| **Create Reservation Tool** | [app/client/tools/create_reservation.py](../../app/client/tools/create_reservation.py) | sqlalchemy, models | ✅ | Insert reservation |
| **Cancel Reservation Tool** | [app/client/tools/cancel_reservation.py](../../app/client/tools/cancel_reservation.py) | sqlalchemy, models | ✅ | Delete reservation |
| **Search Menu Tool** | [app/client/tools/search_menu.py](../../app/client/tools/search_menu.py) | qdrant | ✅ | Vector search menu items |

**Key Files**:
- Agent: [app/client/graph/restaurant/main.py](../../app/client/graph/restaurant/main.py)
- Tools: [app/client/tools/](../../app/client/tools/)
- Models: [app/client/rdb/models.py](../../app/client/rdb/models.py)

---

### Layer 8: Analytics

| Component | Location | Dependencies | Status | Purpose |
|-----------|----------|--------------|--------|---------|
| **Analytics Service** | [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) | openai, gemini, prompts | ✅ | L1/L2/L3 analysis |
| **L1 Rapid Analysis** | [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) (L45-66) | GPT-4o-mini | ✅ | Sentiment + success, <2s |
| **L2 Deep Analysis** | [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) (L68-83) | GPT-4-turbo | ✅ | Quality scoring, 10-30s |
| **L3 Pattern Detection** | [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) (L85-100) | GPT-4-turbo | ✅ | Daily aggregation, 1-5min |
| **LLM Fallback Logic** | [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) (L102-133) | openai → gemini | ✅ | Resilient LLM calls |
| **Analytics Prompts** | [core/prompts/analytics.py](../../core/prompts/analytics.py) | - | ✅ | Structured JSON prompts |
| **Analytics Models** | [app/pc/services/analytics/models.py](../../app/pc/services/analytics/models.py) | sqlalchemy | ✅ | DB schema |
| **Auto-Improvement** | N/A | - | ❌ | **NOT STARTED** |

**Key Files**:
- Service: [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py)
- Prompts: [core/prompts/analytics.py](../../core/prompts/analytics.py)
- Models: [app/pc/services/analytics/models.py](../../app/pc/services/analytics/models.py)

---

## DEPENDENCY MATRIX

### Core → Platform → Client Hierarchy

```
core/
├─ abstraction/interfaces.py → NO DEPENDENCIES (base protocols)
├─ agents/registry.py → abstraction/interfaces.py
├─ engine/supervisor.py → agents/registry.py, abstraction/interfaces.py
├─ events.py → infrastructure/cache.py (Redis)
└─ prompts/analytics.py → NO DEPENDENCIES (pure data)

app/pc/ (Platform Core)
├─ infrastructure/ → external libraries only (sqlalchemy, redis, qdrant)
├─ services/ → infrastructure/, core/
├─ workers/ → services/, core/engine/, core/events
└─ api/ → services/, infrastructure/

app/client/ (Client Logic)
├─ graph/ → core/engine/, core/agents/
├─ tools/ → client/rdb/models.py, infrastructure/
└─ rdb/ → app/pc/infrastructure/database.py
```

### Import Rules

| Source | Can Import From | Cannot Import From |
|--------|-----------------|-------------------|
| `core/` | Only other `core/` modules | `app/` (neither pc/ nor client/) |
| `app/pc/` | `core/`, other `app/pc/` modules | `app/client/` |
| `app/client/` | `core/`, `app/pc/infrastructure/`, `app/pc/services/` | Other `app/client/` submodules ❌ |

**Violation Detection**: Any `import app.client` in `app/pc/` or `core/` = architectural breach

---

### Key Import Chains

**Ingress → Worker → Supervisor Flow**:
```python
# router.py
from app.pc.services.queue.producer import get_queue_pool
from app.pc.api.v1/ingress.schemas import IncomingMessage

# processing.py (worker)
from app.pc.services.context.token_counter import TokenCounter
from core.engine.supervisor import create_supervisor_chain
from core.events import EventManager

# supervisor.py
from core.agents.registry import AgentRegistry
from core.abstraction.interfaces import IAgent
```

**Analytics Flow**:
```python
# analytics_service.py
from core.prompts.analytics import PROMPT_ANALYTICS_L1, L2, L3
import openai
import google.generativeai as genai

# analytics.py (worker)
from app.pc.services.analytics_service import AnalyticsService
from core.events import EventManager
```

---

## INTERFACE/PROTOCOL CATALOG

**Location**: [core/abstraction/interfaces.py](../../core/abstraction/interfaces.py)

### IAgent Protocol

```python
@runtime_checkable
class IAgent(Protocol):
    name: str
    description: str
    tools: List[ITool]
    
    async def process_message(
        self, 
        message: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> Any:
        ...
```

**Implementations**:
- [app/client/graph/restaurant/main.py](../../app/client/graph/restaurant/main.py) → `RestaurantAgent`

**Usage**:
- [core/agents/registry.py](../../core/agents/registry.py) → `AgentRegistry.register(agent: IAgent)`
- [core/engine/supervisor.py](../../core/engine/supervisor.py) → Agent selection logic

---

### ITool Protocol

```python
@runtime_checkable
class ITool(Protocol):
    name: str
    description: str
    
    async def execute(self, **kwargs) -> Any:
        ...
```

**Implementations**:
- [app/client/tools/check_availability.py](../../app/client/tools/check_availability.py)
- [app/client/tools/create_reservation.py](../../app/client/tools/create_reservation.py)
- [app/client/tools/cancel_reservation.py](../../app/client/tools/cancel_reservation.py)
- [app/client/tools/search_menu.py](../../app/client/tools/search_menu.py)

**Usage**:
- [app/client/graph/restaurant/main.py](../../app/client/graph/restaurant/main.py) → Tool binding to agent

---

### IMemory Protocol

```python
@runtime_checkable
class IMemory(Protocol):
    async def get(self, key: str) -> Any:
        ...
        
    async def set(self, key: str, value: Any) -> None:
        ...
```

**Implementations**: None yet (future implementation)

**Intended Use**: Custom memory backends (Redis, Vector DB, etc.)

---

## WORKER REGISTRY

### Worker Function Signatures

All workers follow ARQ pattern:

```python
async def worker_function(ctx: Dict[str, Any], **kwargs) -> Any:
    """
    ctx["redis"]: Redis connection
    ctx["job_id"]: Current job ID
    **kwargs: Job-specific parameters
    """
    ...
```

### Worker Catalog

| Worker Name | Function | File | Queue | Timeout | Dependencies |
|-------------|----------|------|-------|---------|--------------|
| `process_message` | Message processing | [processing.py](../../app/pc/workers/processing.py) | standard | 30s | TokenCounter, ContextOptimizer, Supervisor |
| `summarize_context` | Context summarization | [summarizer.py](../../app/pc/workers/summarizer.py) | background | 45s | OpenAI, Gemini, Redis cache |
| `analyze_l1` | L1 rapid analytics | [analytics.py](../../app/pc/workers/analytics.py) | background | 10s | AnalyticsService |
| `analyze_l2` | L2 deep analytics | [analytics.py](../../app/pc/workers/analytics.py) | background | 30s | AnalyticsService |
| `analyze_l3` | L3 pattern detection | [analytics.py](../../app/pc/workers/analytics.py) | scheduled | 300s | AnalyticsService, ClickHouse |
| `etl_daily_job` | Postgres → ClickHouse | [etl.py](../../app/pc/workers/etl.py) | scheduled | 600s | **PLACEHOLDER** |
| `send_message` | Outbound delivery | ❌ Missing | critical | 15s | **NOT IMPLEMENTED** |

### Worker Configuration

**File**: [app/pc/workers/main.py](../../app/pc/workers/main.py)

```python
class WorkerSettings:
    functions = [
        func(process_message, name="process_message"),
        func(summarize_context, name="summarize_context"),
        func(analyze_l1, name="analyze_l1"),
        # ...
    ]
    redis_settings = RedisSettings(...)
    max_jobs = 20
    job_timeout = 30
```

---

## DATABASE MODELS INDEX

### Platform Core Models

**Location**: [app/pc/infrastructure/database.py](../../app/pc/infrastructure/database.py)

- **Base**: SQLAlchemy declarative base
- **AsyncSession**: Database session factory

### Analytics Models

**Location**: [app/pc/services/analytics/models.py](../../app/pc/services/analytics/models.py)

| Model | Table | Purpose | Columns |
|-------|-------|---------|---------|
| `AnalyticsBasic` | analytics_basic | L1 results | user_id, sentiment, success, duration, timestamp |
| `AnalyticsDeep` | analytics_deep | L2 results | conversation_id, quality_score, issues, recommendations |
| `AnalyticsPatterns` | analytics_patterns | L3 results | period, success_rate, common_issues, trends |

### Client Models

**Location**: [app/client/rdb/models.py](../../app/client/rdb/models.py)

| Model | Table | Purpose | Columns |
|-------|-------|---------|---------|
| `Table` | tables | Restaurant tables | id, table_number, capacity, is_available |
| `Reservation` | reservations | Reservations | id, user_id, table_id, datetime, guests, status |

### Vector Data

**Location**: [app/client/vector/seed_data.json](../../app/client/vector/seed_data.json)

- **Collection**: `restaurant_menu`
- **Schema**: `{name, description, category, price, embedding}`
- **Size**: ~50 menu items

---

## QUICK REFERENCE: WHERE TO FIND THINGS

### "I need to modify..."

| Task | File(s) to Edit |
|------|----------------|
| **Add new ingress endpoint** | [app/pc/api/v1/ingress/router.py](../../app/pc/api/v1/ingress/router.py) |
| **Change queue priorities** | [app/pc/workers/main.py](../../app/pc/workers/main.py) |
| **Add new agent** | 1. Create in `app/client/graph/<name>/main.py`<br/>2. Register via `AgentRegistry.register()` |
| **Add new tool** | 1. Create in `app/client/tools/<name>.py`<br/>2. Add to agent's `tools` list |
| **Modify analytics prompts** | [core/prompts/analytics.py](../../core/prompts/analytics.py) |
| **Change LLM fallback order** | [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py) L102-133 |
| **Add context strategy** | [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) |
| **Add database model** | Client: [app/client/rdb/models.py](../../app/client/rdb/models.py)<br/>Analytics: [app/pc/services/analytics/models.py](../../app/pc/services/analytics/models.py) |
| **Configure logging** | [app/pc/infrastructure/logging_config.py](../../app/pc/infrastructure/logging_config.py) |
| **Add Prometheus metric** | [app/pc/infrastructure/monitoring.py](../../app/pc/infrastructure/monitoring.py) |

### "I need to understand..."

| Concept | Documentation | Code Reference |
|---------|---------------|----------------|
| **How messages flow** | [INTEGRATION_GUIDE.md](./INTEGRATION_GUIDE.md) | [diagrams/data_flow_actual.mermaid](./diagrams/data_flow_actual.mermaid) |
| **LLM fallback strategy** | [ARCHITECTURAL_DECISIONS.md](./ARCHITECTURAL_DECISIONS.md) | [analytics_service.py](../../app/pc/services/analytics_service.py) L102-133 |
| **Agent orchestration** | [doc/phase4_core_engine.md](../phase4_core_engine.md) | [supervisor.py](../../core/engine/supervisor.py) |
| **Queue system** | [doc/phase3_context_queues.md](../phase3_context_queues.md) | [queue.py](../../app/pc/infrastructure/queue.py) |
| **Context optimization** | [doc/phase3_context_queues.md](../phase3_context_queues.md) | [context_optimizer.py](../../app/pc/services/context/context_optimizer.py) |
| **Analytics pipeline** | [doc/phase5_analytics.md](../phase5_analytics.md) | [analytics_service.py](../../app/pc/services/analytics_service.py) |

---

## RELATED DOCUMENTS

- **Implementation Status**: [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md)
- **Integration Guide**: [INTEGRATION_GUIDE.md](./INTEGRATION_GUIDE.md)
- **Pending Work**: [PENDING_WORK.md](./PENDING_WORK.md)
- **Architectural Decisions**: [ARCHITECTURAL_DECISIONS.md](./ARCHITECTURAL_DECISIONS.md)
- **Diagrams Comparison**: [DIAGRAMS_COMPARISON.md](./DIAGRAMS_COMPARISON.md)

---

**Navigation Tip**: Use Ctrl+F to search for specific files, components, or concepts in this document.
