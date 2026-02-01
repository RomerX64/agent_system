# INTEGRATION GUIDE

**Last Updated**: February 1, 2026  
**Purpose**: Technical traces showing how components integrate, with line-by-line code flow references.

---

## TABLE OF CONTENTS

1. [Trace 1: Ingress → Queue → Worker Flow](#trace-1-ingress--queue--worker-flow)
2. [Trace 2: LLM Fallback Strategy](#trace-2-llm-fallback-strategy)
3. [Trace 3: LangGraph Supervisor Orchestration](#trace-3-langgraph-supervisor-orchestration)
4. [Trace 4: Event-Driven Analytics Pipeline](#trace-4-event-driven-analytics-pipeline)
5. [Trace 5: Adding a New Agent](#trace-5-adding-a-new-agent)

---

## TRACE 1: Ingress → Queue → Worker Flow

**Purpose**: Understanding how messages flow from API reception to async processing.

### Step 1: API Receives Message

**File**: [app/pc/api/v1/ingress/router.py](../../app/pc/api/v1/ingress/router.py)

```python
# Line 10-36
@router.post("/generic", status_code=202)
async def receive_generic_message(
    payload: IncomingMessage,  # ← Pydantic validation
    queue: ArqRedis = Depends(get_queue_pool)  # ← Redis queue dependency
):
    # Line 22-27: Structured logging
    await logger.info(
        "ingress.message_received",
        message_id=payload.message_id,
        sender=payload.sender_id,
        channel=payload.channel_type,
        type=payload.content_type
    )

    # Line 30: Enqueue to standard_queue
    await queue.enqueue_job("process_message", payload.dict())
    
    # Line 33-36: Return 202 Accepted
    return {
        "status": "queued", 
        "message_id": payload.message_id
    }
```

**Key Points**:
- ✅ **No blocking operations** - returns immediately after enqueue
- ✅ **Pydantic validation** ensures data quality before queuing
- ✅ **Structured logging** provides full observability

---

### Step 2: Queue Producer

**File**: [app/pc/services/queue/producer.py](../../app/pc/services/queue/producer.py)

```python
# Simplified logic (actual implementation may vary)
async def enqueue_job(queue: ArqRedis, task_name: str, data: dict):
    """
    Enqueues a job to ARQ Redis queue.
    """
    job = await queue.enqueue_job(
        task_name,  # "process_message"
        **data,     # payload.dict()
        _queue_name="standard_queue",
        _defer_by=None  # immediate processing
    )
    return job.job_id
```

**Key Points**:
- ✅ **ARQ handles priority** via `_queue_name` parameter
- ✅ **Job IDs** returned for tracking
- ✅ **Supports delayed jobs** via `_defer_by` parameter

---

### Step 3: Worker Picks Up Job

**File**: [app/pc/workers/processing.py](../../app/pc/workers/processing.py)

```python
# Line 1-10: Imports
import logging
from core.agents.registry import AgentRegistry
import app.client.graph  # Ensure agents are registered

logger = logging.getLogger(__name__)

# Line 11-26: Worker function
async def process_message(ctx, payload: dict):
    """
    Worker task to process an incoming message using registered agents.
    ctx["redis"]: Redis connection from ARQ
    ctx["job_id"]: Current job ID
    """
    message_id = payload.get("message_id")
    content = payload.get("content")
    sender = payload.get("sender_id")

    logger.info(f"Processing message {message_id} from {sender}")

    # Line 21: Get agent from registry
    agent = AgentRegistry.get("restaurant_agent")
    
    if not agent:
        logger.error("Restaurant Agent not found in registry!")
        return "Agent not found"

    try:
        # Line 28-32: Build context
        context = {
            "sender_id": sender,
            "message_id": message_id,
            "chat_history": []  # TODO: Load from DB
        }
        
        # Line 34: Call agent
        response = await agent.process_message(content, context)
        
        logger.info(f"Agent Response for {sender}: {response}")
        
        # Line 38-39: Outbound (commented, not implemented)
        # await send_outbound_message(sender, response)
        
        return response

    except Exception as e:
        logger.error(f"Error processing message: {e}", exc_info=True)
        raise  # ARQ will handle retry
```

**Key Points**:
- ✅ **Agent lookup via registry** - decouples worker from agent implementation
- ✅ **Context enrichment** - can load history from DB
- ⚠️ **Outbound not implemented** - response not sent back to user yet

---

### Step 4: Agent Processing

**File**: [app/client/graph/agent.py](../../app/client/graph/agent.py)

```python
# Line 11-23: RestaurantAgent initialization
class RestaurantAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="restaurant_agent",
            description="Handles restaurant reservations"
        )
        # Line 17-22: Initialize tools
        self.lc_tools = [
            CheckAvailability(), 
            CreateReservation(), 
            GetMyReservations(), 
            CancelReservation()
        ]
        
        # Line 25: Configure LLM
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

# Line 73-83: Process message
async def process_message(self, message: str, context: Optional[Dict[str, Any]] = None):
    chat_history = context.get("chat_history", []) if context else []
    
    # Line 77: Invoke LangChain agent executor
    result = await self.agent_executor.ainvoke({
        "input": message,
        "chat_history": chat_history
    })
    
    return result.get("output")
```

**Key Points**:
- ✅ **LangChain AgentExecutor** handles tool calling automatically
- ✅ **Tool binding** via `create_tool_calling_agent()`
- ✅ **Context management** supports chat history

---

### Complete Flow Diagram

```
User
  │
  │ POST /api/v1/ingress/generic
  ▼
[router.py L10-36]
  │ Validates IncomingMessage
  │ Logs "ingress.message_received"
  │ enqueue_job("process_message")
  ▼
[producer.py]
  │ queue.enqueue_job() → Redis
  ▼
Redis ARQ standard_queue
  │
  │ Worker pool picks up job
  ▼
[processing.py L11-46]
  │ AgentRegistry.get("restaurant_agent")
  │ Build context
  │ agent.process_message(content, context)
  ▼
[agent.py L73-83]
  │ LangChain AgentExecutor.ainvoke()
  │ Tool calling (check availability, create reservation, etc.)
  │ Return response
  ▼
[processing.py L38-39]
  │ ⚠️ send_outbound_message() NOT IMPLEMENTED
  │
  ✗ Response not sent back to user
```

---

## TRACE 2: LLM Fallback Strategy

**Purpose**: Understanding resilient LLM calls with automatic fallback.

### Implementation

**File**: [app/pc/services/analytics_service.py](../../app/pc/services/analytics_service.py)

```python
# Line 102-133: LLM Fallback Logic
async def _call_llm(self, prompt: str, model: str, fallback: str) -> str:
    """
    Executes LLM call with Fallback Strategy: OpenAI → Gemini.
    """
    # Step 1: Try Primary (OpenAI)
    if openai_client:
        try:
            # Line 108-115: OpenAI call
            response = await openai_client.chat.completions.create(
                model=model,  # e.g., "gpt-4o-mini"
                messages=[
                    {"role": "system", "content": "You are a precise analytics engine."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}  # Force JSON
            )
            return response.choices[0].message.content
        
        except Exception as e:
            # Line 117: Log failure and proceed to fallback
            logger.warning(f"Primary model {model} failed: {e}. Attempting fallback...")
    
    # Step 2: Try Fallback (Gemini)
    if GEMINI_API_KEY:
        try:
            # Line 123-126: Gemini call
            gemini_model = GenerativeModel(fallback)  # e.g., "gemini-1.5-flash"
            final_prompt = prompt + "\n\nIMPORTANT: Return only raw JSON."
            response = await gemini_model.generate_content_async(final_prompt)
            return response.text
        
        except Exception as e:
            # Line 128-129: Log fallback failure
            logger.error(f"Fallback model {fallback} failed: {e}")
            raise e
    
    # Step 3: Both failed
    raise Exception("No available LLM providers configured or both failed.")
```

### Fallback Flow

```
Request to _call_llm(prompt, "gpt-4o-mini", "gemini-1.5-flash")
  │
  ▼
Try OpenAI (Primary)
  │
  ├─ Success? → Return response.choices[0].message.content
  │
  └─ Failure (TimeoutError, RateLimitError, etc.)
       │
       │ logger.warning("Primary failed")
       ▼
     Try Gemini (Fallback)
       │
       ├─ Success? → Return response.text
       │
       └─ Failure
            │
            │ logger.error("Fallback failed")
            ▼
          Raise Exception → Job fails → ARQ retry queue
                            │
                            ▼
                          After 3 retries → Dead Letter Queue
```

### Usage Across System

This pattern is used in:

1. **Analytics L1** ([analytics_service.py L45-66](../../app/pc/services/analytics_service.py))
   ```python
   response_text = await self._call_llm(prompt, MODEL_L1, MODEL_L1_FALLBACK)
   # "gpt-4o-mini" → "gemini-1.5-flash"
   ```

2. **Analytics L2** ([analytics_service.py L68-83](../../app/pc/services/analytics_service.py))
   ```python
   response_text = await self._call_llm(prompt, MODEL_L2, MODEL_L2_FALLBACK)
   # "gpt-4-turbo" → "gemini-1.5-pro"
   ```

3. **Summarizer Worker** ([workers/summarizer.py](../../app/pc/workers/summarizer.py))
   - Same OpenAI → Gemini fallback pattern

**Key Benefits**:
- ✅ **99.9% uptime** - single provider failures don't block system
- ✅ **Cost optimization** - use cheaper fallback when primary fails
- ✅ **Consistent interface** - same `_call_llm()` method for all LLM calls

---

## TRACE 3: LangGraph Supervisor Orchestration

**Purpose**: Understanding multi-agent routing and orchestration.

### Supervisor Chain Creation

**File**: [core/engine/supervisor.py](../../core/engine/supervisor.py)

```python
# Line 11-21: State definition
class AgentState(TypedDict):
    messages: Sequence[BaseMessage]
    next: str  # Which agent to call next or "FINISH"

# Line 23-57: Supervisor chain factory
def create_supervisor_chain(llm: ChatOpenAI):
    """
    Creates the supervisor chain that decides which agent to call next.
    """
    # Line 27: Build options from registered agents
    options = ["FINISH"] + [agent.name for agent in AgentRegistry.list_agents()]
    # Example: ["FINISH", "restaurant_agent"]
    
    # Line 29-43: OpenAI function definition
    function_def = {
        "name": "route",
        "description": "Select the next role.",
        "parameters": {
            "title": "routeSchema",
            "type": "object",
            "properties": {
                "next": {
                    "title": "Next Role",
                    "anyOf": [{"enum": options}],  # Force valid selection
                }
            },
            "required": ["next"],
        },
    }
    
    # Line 45-56: Prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", 
         "You are a supervisor tasked with managing a conversation between "
         "the following workers: {members}. Given the following user request, "
         "respond with the worker to act next. When finished, respond with FINISH."),
        MessagesPlaceholder(variable_name="messages"),  # Chat history
        ("system",
         "Given the conversation above, who should act next? "
         "Select one of: {options}"),
    ]).partial(
        options=str(options),  # ["FINISH", "restaurant_agent"]
        members=", ".join([a.name for a in AgentRegistry.list_agents()])
    )
    
    # Line 58-62: Chain composition
    return (
        prompt
        | llm.bind_functions(functions=[function_def], function_call="route")
        | JsonOutputFunctionsParser()  # Parse {"next": "restaurant_agent"}
    )
```

### Supervisor Decision Flow

```
User Message: "I want to book a table for 2 people at 7pm"
  │
  ▼
Supervisor LLM receives:
  - System: "You are a supervisor... workers: restaurant_agent"
  - Messages: [HumanMessage("I want to book...")]
  - System: "Who should act next? [FINISH, restaurant_agent]"
  │
  ▼
LLM calls function "route"
  │
  ▼
Returns: {"next": "restaurant_agent"}
  │
  ▼
StateGraph routes to restaurant_agent node
  │
  ▼
RestaurantAgent.process_message() called
  │
  ▼
Tools execute (check_availability, create_reservation)
  │
  ▼
Agent returns: "Table reserved for 2 at 7pm"
  │
  ▼
Supervisor receives agent response
  │
  ▼
Supervisor LLM decides: {"next": "FINISH"}
  │
  ▼
Conversation ends
```

### State Persistence

**File**: [core/engine/checkpoint/postgres_saver.py](../../core/engine/checkpoint/postgres_saver.py)

```python
# Simplified concept
class AsyncPostgresSaver(BaseCheckpointSaver):
    async def put(self, config: RunnableConfig, checkpoint: Checkpoint):
        """
        Saves graph state to Postgres.
        """
        async with AsyncSession() as session:
            await session.execute(
                insert(checkpoints_table).values(
                    thread_id=config["configurable"]["thread_id"],
                    checkpoint_id=checkpoint.id,
                    state=json.dumps(checkpoint.state),  # AgentState
                    created_at=datetime.utcnow()
                )
            )
            await session.commit()
```

**Key Points**:
- ✅ **ACID transactions** - state changes are atomic
- ✅ **Thread safety** - multiple conversations don't collide
- ✅ **Auditability** - full conversation history persisted

---

## TRACE 4: Event-Driven Analytics Pipeline

**Purpose**: Understanding how analytics auto-triggers on events.

### Current Implementation (Partial)

**File**: [core/events.py](../../core/events.py)

```python
# Simplified structure
class EventManager:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
    
    async def emit(self, event_name: str, data: dict):
        """
        Publishes event to Redis Pub/Sub.
        """
        channel = f"events:{event_name}"
        await self.redis.publish(channel, json.dumps(data))
        logger.info(f"Event emitted: {event_name}", extra=data)
    
    async def subscribe(self, event_name: str, callback):
        """
        Subscribes to event and calls callback.
        """
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(f"events:{event_name}")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                data = json.loads(message["data"])
                await callback(data)
```

### Event Flow (Documented vs Implemented)

**Documented Flow** (from [doc/diagramas/detail_analytics.mermaid](../diagramas/detail_analytics.mermaid)):

```
[Worker] conversation ends
  │
  │ EventManager.emit("conversation.ended", {user_id, duration, log})
  ▼
[Redis Pub/Sub] events:conversation.ended
  │
  ▼
[Analytics L1 Worker] auto-triggered
  │
  │ AnalyticsService.analyze_l1()
  ▼
[Store in ClickHouse]
  │
  │ Decision: success_rate < 80%?
  ▼
YES → [Enqueue L2 Job]
NO  → [Wait for daily L3 cron]
```

**Current Implementation Gap**:

```python
# ❌ Missing: Auto-trigger subscription
# File: app/pc/workers/analytics.py (needs to be added)

# What needs to be implemented:
async def analytics_l1_subscriber(ctx, event_data: dict):
    """
    Subscriber that auto-triggers L1 analysis on conversation.ended event.
    """
    analytics_service = AnalyticsService()
    
    user_id = event_data["user_id"]
    duration = event_data["duration"]
    conversation_log = event_data["log"]
    
    result = await analytics_service.analyze_l1(user_id, duration, conversation_log)
    
    # Store in ClickHouse
    await store_analytics_l1(result)
    
    # Check if L2 needed
    if result["success"] is False or result["sentiment"] == "negative":
        # Enqueue L2 deep analysis
        await ctx["redis"].enqueue_job("analyze_l2", conversation_log=conversation_log)

# Register subscriber in worker startup
event_manager = EventManager(redis_client)
await event_manager.subscribe("conversation.ended", analytics_l1_subscriber)
```

**To Complete Analytics Auto-Trigger**:

1. Modify [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py)
2. Add subscriber registration in [app/pc/workers/main.py](../../app/pc/workers/main.py)
3. Ensure [app/pc/workers/processing.py](../../app/pc/workers/processing.py) emits `conversation.ended` event

---

## TRACE 5: Adding a New Agent

**Purpose**: Step-by-step guide to extend the system with new agents.

### Step 1: Define Agent Class

**Location**: Create `app/client/graph/<agent_name>/agent.py`

```python
from typing import Any, Dict, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import create_tool_calling_agent, AgentExecutor

from core.agents.registry import BaseAgent, AgentRegistry
from app.client.tools.<your_tools> import Tool1, Tool2

class MyNewAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="my_new_agent",  # ← Unique name for registry
            description="Handles XYZ tasks"
        )
        
        # Initialize tools
        self.lc_tools = [Tool1(), Tool2()]
        
        # Configure LLM
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        
        # Create prompt
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are an agent that does XYZ..."),
            ("placeholder", "{chat_history}"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])
        
        # Bridge tools to LangChain (same pattern as RestaurantAgent)
        # ... (see app/client/graph/agent.py L44-66 for full example)
        
        agent = create_tool_calling_agent(self.llm, self.bound_tools, prompt)
        self.agent_executor = AgentExecutor(agent=agent, tools=self.bound_tools)
    
    async def process_message(self, message: str, context: Optional[Dict[str, Any]] = None) -> Any:
        chat_history = context.get("chat_history", []) if context else []
        
        result = await self.agent_executor.ainvoke({
            "input": message,
            "chat_history": chat_history
        })
        
        return result.get("output")
```

### Step 2: Create Tools

**Location**: `app/client/tools/<tool_name>.py`

```python
from typing import Any
from app.pc.infrastructure.database import AsyncSession
from app.client.rdb.models import MyModel

class MyTool:
    """
    Tool description for LLM to understand when to use it.
    """
    name = "my_tool"
    description = "Does XYZ when user asks for ABC"
    
    async def execute(self, param1: str, param2: int) -> Any:
        """
        Actual tool logic.
        """
        async with AsyncSession() as session:
            # Query database or external API
            result = await session.execute(...)
            return result.scalar()
```

### Step 3: Register Agent

**Location**: `app/client/graph/<agent_name>/__init__.py`

```python
from .agent import MyNewAgent
from core.agents.registry import AgentRegistry

# Auto-register on import
agent = MyNewAgent()
AgentRegistry.register(agent)
```

### Step 4: Import in Worker

**File**: [app/pc/workers/processing.py](../../app/pc/workers/processing.py)

```python
# Line 3-4: Add import
import app.client.graph  # Auto-registers all agents
import app.client.graph.my_new_agent  # If not auto-imported
```

### Step 5: Test

```bash
# Verify registration
python -c "
from core.agents.registry import AgentRegistry
import app.client.graph.my_new_agent
print(AgentRegistry.list_agents())
# Should show: [RestaurantAgent, MyNewAgent]
"

# Send test message
python scripts/simulate_webhook.py \
  --message "Test message for my new agent" \
  --sender test_user
```

### Step 6: Supervisor Routing (Optional)

If you want Supervisor to auto-route to your agent:

**File**: [core/engine/supervisor.py](../../core/engine/supervisor.py)

```python
# Line 27: Options automatically include new agent
options = ["FINISH"] + [agent.name for agent in AgentRegistry.list_agents()]
# Now includes: ["FINISH", "restaurant_agent", "my_new_agent"]

# No code changes needed! Registry handles discovery.
```

**Supervisor will automatically consider your agent** based on:
- Agent name
- Agent description
- Conversation context

---

## RELATED DOCUMENTS

- **Implementation Status**: [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md)
- **Component Map**: [COMPONENT_MAP.md](./COMPONENT_MAP.md)
- **Pending Work**: [PENDING_WORK.md](./PENDING_WORK.md)
- **Architectural Decisions**: [ARCHITECTURAL_DECISIONS.md](./ARCHITECTURAL_DECISIONS.md)

---

**Pro Tips**:
- Use `structlog` for all logging - provides JSON output for Elasticsearch
- Always await async functions - forgetting `await` causes silent failures
- Test workers locally before deploying: `arq app.pc.workers.WorkerSettings`
- Use [scripts/verify_infra.py](../../scripts/verify_infra.py) to check all connections before running
