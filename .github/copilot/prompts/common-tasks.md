# Common Tasks & Prompts
## Ready-to-Use @workspace Prompts for Development

**Last Updated**: February 1, 2026

---

## Table of Contents
1. [Create New Agent](#create-new-agent)
2. [Create New Tool](#create-new-tool)
3. [Add Tests](#add-tests)
4. [Improve Documentation](#improve-documentation)
5. [Debug Async Issues](#debug-async-issues)
6. [Add New Endpoint](#add-new-endpoint)
7. [Optimize Query](#optimize-query)
8. [Add Event Publishing](#add-event-publishing)

---

## Create New Agent

### Use Case
Adding a new intelligent agent to handle a specific workflow (e.g., SupportTicketAgent, SalesAgent)

### Prompt Template
```
Create a new agent following project patterns:

Name: [AgentName]
Purpose: [What does this agent handle]
Tools Required: [List tools it needs]
LLM Model: [gpt-4o-mini or gemini-pro]

Requirements:
1. File: app/client/graph/[agent_name].py
2. Inherit from BaseAgent
3. Implement async def process_message(message, context=None)
4. Register with AgentRegistry
5. Include tools from app/client/tools/
6. Add docstring (Google style)
7. Include error handling with event emission
8. Type hints on all parameters and returns
9. Tests in tests/test_[agent_name].py

Follow the RestaurantAgent pattern in app/client/graph/agent.py as reference.
```

### Example Prompt
```
@workspace Create a new SupportTicketAgent:

Name: SupportTicketAgent
Purpose: Handles customer support tickets - creates, updates, assigns
Tools Required:
- CreateTicket(title, description, priority, customer_id) → ticket_id
- UpdateTicket(ticket_id, status, notes) → success
- GetTicketsByCustomer(customer_id) → List[Ticket]
- AssignTicket(ticket_id, agent_id) → success

LLM: gpt-4o-mini

Use same structure as RestaurantAgent but for support workflow.
Include tool_executed event emission for all tool calls.
```

---

## Create New Tool

### Use Case
Building a new business capability that agents can invoke (database queries, API calls, etc.)

### Prompt Template
```
Create a new business tool:

Tool Name: [ToolName]
Description: [What it does]
Input Parameters: [param1: type, param2: type, ...]
Return Type: [Structured output (Pydantic model preferred)]
Implementation Logic: [High level]

Requirements:
1. File: app/client/tools/[tool_name].py
2. Implement ITool protocol from core/abstraction/interfaces
3. Define name and description as class attributes
4. Implement async def execute(**kwargs) → Dict or Pydantic model
5. Include input validation (Pydantic models)
6. Handle errors gracefully
7. Emit TOOL_EXECUTED event with success/failure
8. Type hints on all parameters
9. Docstring with Args, Returns, Raises, Examples
10. Unit tests in tests/test_tools/test_[tool_name].py

Reference: app/client/tools/reservation_tools.py
```

### Example Prompt
```
@workspace Create a new CheckInventoryTool:

Tool Name: CheckInventoryTool
Description: Check product availability and stock levels
Input Parameters:
- product_id: str (required)
- warehouse_id: Optional[str] (optional, defaults to primary)

Return Type: Structured response
{
    "available": bool,
    "quantity": int,
    "warehouse_id": str,
    "last_updated": datetime,
    "message": str
}

Implementation Logic:
- Query warehouse database for product stock
- Return availability status and quantity
- Handle product_not_found gracefully
- Emit tool_executed event

Use SQLAlchemy AsyncSession from DatabaseManager
Include comprehensive error handling
Add fixtures for testing with mock database
```

---

## Add Tests

### Use Case
Ensuring code quality and catching regressions

### Prompt Template
```
Write comprehensive tests for [component]:

Component: [ClassName or function_name]
File: [Path to component]
Test Type: [unit/integration/e2e]

Requirements:
1. Use pytest + pytest-asyncio for async
2. Mock external dependencies (DB, Redis, LLM APIs)
3. Test happy path, error cases, edge cases
4. Use fixtures from conftest.py or create new
5. Parametrize tests for multiple scenarios
6. Include docstrings explaining test purpose
7. Aim for >80% code coverage
8. File: tests/test_[component_name].py or tests/unit/test_[...].py

Test Scenarios to Cover:
- [Scenario 1]
- [Scenario 2]
- [Error case 1]
- [Edge case 1]

Reference: tests/test_analytics_flow.py
```

### Example Prompt
```
@workspace Write tests for RestaurantAgent:

Component: RestaurantAgent
File: app/client/graph/agent.py
Test Type: unit + integration

Test Scenarios:
1. process_message with valid reservation request
2. process_message with invalid date
3. process_message triggers tool correctly
4. process_message handles LLM timeout gracefully
5. Agent is properly registered in AgentRegistry
6. Context is loaded from database
7. Error response when agent not in registry
8. Concurrent message processing

Requirements:
- Mock OpenAI API (use pytest-mock)
- Mock database queries (use AsyncSession fixture)
- Mock Redis cache
- Test both async and error paths
- Parametrize for different message types
- Include fixtures for test data
```

---

## Improve Documentation

### Use Case
Keeping documentation aligned with code

### Prompt Template
```
Improve documentation for [component/module]:

Current File: [documentation_file.md]
Component: [What's documented]
Issues: [What needs improvement]

Requirements:
1. Keep architectural decisions intact
2. Add/clarify unclear sections
3. Include code examples from actual files
4. Add diagrams if explaining complex flows
5. Link to relevant source files
6. Use consistent formatting and tone
7. Include "Last Updated" date
8. Add table of contents if >2000 words

Focus Areas:
- [Area 1]
- [Area 2]
- [Add missing sections]

Reference: .github/copilot/context/project-context.md
```

### Example Prompt
```
@workspace Improve the instructions.md file:

Current File: .github/copilot/instructions.md
Component: Architecture & Patterns section

Issues:
- Core-Client separation needs clearer example
- Protocol interfaces section too abstract
- Missing common error solutions
- Agent registry flow needs diagram

Improvements:
1. Add visual diagram for VSA layers
2. Clarify protocol vs inheritance difference
3. Add troubleshooting section with solutions
4. Link code examples from actual files
5. Add "Common Commands" quick reference

Keep structure, enhance clarity and examples.
```

---

## Debug Async Issues

### Use Case
Fixing async/await errors, event loop problems, deadlocks

### Prompt Template
```
Debug async/await issue:

Error Message: [Exact error from logs]
File: [File where error occurs]
Code Snippet: [Problematic code]
Expected Behavior: [What should happen]

Symptoms:
- [Symptom 1]
- [Symptom 2]
- [When does it occur]

Environment:
- Python version
- OS
- Other relevant details

Requirements for Fix:
1. Ensure all I/O operations use await
2. Use async context managers (async with)
3. Don't mix sync and async code
4. Check for proper event loop lifecycle
5. Verify no blocking operations

Reference: .github/copilot/instructions.md#troubleshooting
```

### Example Prompt
```
@workspace Debug async error in process_message:

Error: RuntimeError: Event loop is closed

File: app/pc/workers/processing.py
Function: process_message

Code:
```python
async def process_message(ctx, payload):
    session = db.session()  # BLOCKING?
    result = session.query(Message).all()  # BLOCKING?
    return result
```

Expected: Async processing of messages without blocking

Issues:
- Probably mixing sync and async
- Need to use AsyncSession
- Need to use await on all I/O

Fix with:
- AsyncSession from infrastructure/database.py
- Use async with for context
- Add await on execute()
- Ensure all database operations are async
```

---

## Add New Endpoint

### Use Case
Creating new FastAPI endpoints for webhooks or REST APIs

### Prompt Template
```
Add new FastAPI endpoint:

Endpoint: [METHOD] /api/v1/[path]
Purpose: [What it does]
Input: [Request body schema]
Output: [Response body schema]
Auth: [Required/Optional]
Rate Limit: [Per-user/global limit]

Requirements:
1. File: app/pc/api/v1/[module]/router.py
2. Use Pydantic models for request/response
3. Add input validation
4. Handle errors with HTTPException
5. Include docstring with summary, params, returns
6. Add type hints
7. Emit events if significant operation
8. Check rate limits
9. Validate authentication
10. Log important operations

Reference: app/pc/api/v1/ingress/router.py
```

### Example Prompt
```
@workspace Add endpoint to send message:

Endpoint: POST /api/v1/messages/send
Purpose: Send message to user via specified channel

Input:
- recipient_id: str (user identifier)
- message: str (message content, max 4096 chars)
- channel: str (whatsapp, telegram, sms)
- metadata: Optional[Dict] (custom data)

Output:
- message_id: str
- status: str (sent, queued, failed)
- error: Optional[str]

Requirements:
- Validate message not empty
- Check rate limits (100 req/sec per user)
- Enqueue to send_message worker
- Return immediately (async)
- Include tests

Model example:
```python
class SendMessageRequest(BaseModel):
    recipient_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1, max_length=4096)
    channel: str = Field(default="whatsapp")
```
```

---

## Optimize Query

### Use Case
Improving database query performance

### Prompt Template
```
Optimize database query:

Current Query: [SQL or SQLAlchemy code]
File: [File location]
Performance Issue: [What's slow]
Impact: [How many times called]

Current Performance:
- Query time: [milliseconds]
- Frequency: [calls per second]
- Problem: [N+1, missing index, etc.]

Requirements:
1. Use SQLAlchemy select() syntax
2. Add necessary indexes in migration
3. Use joins instead of lazy loading
4. Add query caching if applicable
5. Include execution plan analysis
6. Benchmark before/after
7. Add test with timing
8. Document changes

Reference Patterns:
- Batch loading with selectinload
- Query caching with Redis
- Index creation in migrations
```

### Example Prompt
```
@workspace Optimize query in get_user_conversations:

File: app/client/tools/reservation_tools.py
Current Query: N+1 problem loading user + messages

Issue:
- Loops through 100 users
- For each user, loads messages separately
- Results in 101 queries instead of 1

Current code:
```python
users = session.query(User).all()
for user in users:
    messages = session.query(Message).filter(Message.user_id == user.id)
```

Fix should:
- Use single JOIN query
- Load messages in one trip
- Use selectinload or joinedload
- Add index on (user_id, timestamp)
- Cache in Redis for 5 minutes
- Include before/after timing test
```

---

## Add Event Publishing

### Use Case
Making operations observable by emitting events

### Prompt Template
```
Add event publishing to [operation]:

Operation: [Function/method name]
File: [File path]
Purpose: [Why emit events]
Event Type: [From EventTypes enum]
Data to Emit: [What information to include]

Requirements:
1. Import EventManager and EventTypes
2. Call await event_manager.publish()
3. Include operation metadata (user_id, duration, etc.)
4. Emit on success and failure separately
5. Don't block operation while publishing (fire and forget)
6. Log if publishing fails

Event Structure:
```python
await event_manager.publish(
    channel="analytics",
    event_type=EventTypes.XXX,
    data={
        "user_id": str,
        "duration": float,
        "success": bool,
        "error": Optional[str]
    }
)
```

Reference: app/pc/workers/processing.py
```

### Example Prompt
```
@workspace Add event publishing to CreateReservation tool:

Operation: CreateReservation.execute()
File: app/client/tools/reservation_tools.py
Purpose: Track all reservation attempts for analytics

Event Types Needed:
1. TOOL_EXECUTED (success) - when reservation created
2. TOOL_EXECUTED (failure) - when reservation fails

Data to Emit on Success:
- user_id: str
- tool_name: "create_reservation"
- duration: float (seconds)
- success: true
- reservation_id: str
- date, time, party_size

Data to Emit on Failure:
- user_id: str
- tool_name: "create_reservation"
- duration: float
- success: false
- error_type: str
- error_message: str

Example:
```python
start = time.time()
try:
    result = await db.create_reservation(...)
    await event_manager.publish(
        channel="analytics",
        event_type=EventTypes.TOOL_EXECUTED,
        data={
            "tool_name": "create_reservation",
            "success": True,
            "duration": time.time() - start,
            "reservation_id": result.id
        }
    )
except Exception as e:
    await event_manager.publish(
        channel="analytics",
        event_type=EventTypes.ERROR_OCCURRED,
        data={...}
    )
```

Emit in finally block or separately to not block operation.
```

---

## Quick Command Reference

### Development Server
```bash
# Start all services
docker compose up -d

# Start FastAPI server
python -m uvicorn app.pc.main:app --reload --host 0.0.0.0 --port 8000

# Start worker
python -m arq app.pc.workers.main.worker_main --burst

# View logs
docker compose logs -f api
docker compose logs -f redis
```

### Testing
```bash
# Run all tests
pytest tests/ -v

# Run specific test
pytest tests/test_restaurant_agent.py::test_process_message -v

# Run with coverage
pytest --cov=app --cov=core tests/ --cov-report=html

# Run only unit tests (no Docker needed)
pytest tests/unit/ -v -m "not integration"
```

### Database
```bash
# Access PostgreSQL
docker compose exec postgres psql -U agent_user -d agent_db

# Create migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# View migration history
alembic history
```

### Vector DB
```bash
# Access Qdrant UI
http://localhost:6333/docs

# Create collection
curl -X PUT http://localhost:6333/collections/conversations \
  -H "Content-Type: application/json" \
  -d '{"vectors": {"size": 1536, "distance": "Cosine"}}'
```

### Analytics
```bash
# ClickHouse queries
docker compose exec clickhouse clickhouse-client

# Grafana dashboards
http://localhost:3000
```

---

## Tips for Using These Prompts

1. **Copy and customize**: Each prompt is a template. Replace `[brackets]` with your values
2. **Be specific**: More details → better code generation
3. **Link to references**: Point to similar code in the project
4. **Provide context**: Include error messages, expected behavior, constraints
5. **Ask for tests**: Always include tests in your requirements
6. **Chain prompts**: Use output from one prompt as input to another

---

**Last Updated**: February 1, 2026
**Version**: 1.0
