# Agent SDK Design Document

## 1. Problem Statement
Currently, creating a new agent involves:
1.  Inheriting from `BaseAgent`.
2.  Manually instantiating `ChatOpenAI`, `AgentExecutor`, and tools in `__init__`.
3.  Manually registering the instance via `AgentRegistry.register()`.
4.  Ensuring the module is imported in `app/client/graph/__init__.py`.

This process is error-prone, repetitive, and requires deep knowledge of the system internals.

## 2. Proposed Solution: The Agent SDK
We will create a streamlined SDK that abstract away the complexity, allowing developers to focus on agent logic.

### 2.1. The `@agent` Decorator
A simple decorator to handle registration automatically.

```python
from core.sdk import agent, BaseAgent

@agent(name="travel_agent", description="Handles travel bookings")
class TravelAgent(BaseAgent):
    ...
```

### 2.2. Enhanced `BaseAgent`
A more powerful base class that handles common setup.

```python
class BaseAgent:
    def __init__(self, tools: List[Tool] = None, model: str = "gpt-4o-mini"):
        self.llm = ChatOpenAI(model=model)
        self.tools = tools or []
        self.executor = self._create_executor()

    def _create_executor(self):
        # Automates AgentExecutor creation with standard prompt
        ...

    async def process_message(self, message: str, context: Dict) -> str:
        # Standardized wrapper with error handling and logging
        try:
            return await self.executor.ainvoke(...)
        except Exception as e:
            logger.error(...)
            return "I encountered an error."
```

### 2.3. Directory Structure
We will standardize the agent directory structure using a CLI tool.

```
app/client/agents/
  ├── __init__.py      # Auto-discovery
  ├── travel/          # Agent Package
  │   ├── __init__.py
  │   ├── agent.py     # Agent Logic
  │   └── tools.py     # Agent Tools
  └── support/
      ...
```

### 2.4. CLI Scaffolding
A command-line tool to generate new agents.

```bash
python manage.py create-agent --name "Travel" --description "Book flights"
```

Generates:
- `app/client/agents/travel/agent.py` (with boilerplate)
- `app/client/agents/travel/tools.py` (empty toolset)

## 3. Implementation Plan

### Phase 1: Core SDK
1.  Create `core/sdk/` package.
2.  Implement `BaseAgent` with auto-configuration.
3.  Implement `@agent` and `AgentRegistry` auto-discovery.

### Phase 2: Refactoring
1.  Migrate `RAGAgent` to use the new SDK.
2.  Verify backward compatibility.

### Phase 3: Tooling
1.  Create `scripts/create_agent.py`.
2.  Document the "New Agent Flow".

## 4. Example: Before vs After

**Before:**
```python
class MyAgent(BaseAgent):
    def __init__(self):
        super().__init__("my_agent", "desc")
        self.llm = ChatOpenAI(...)
        self.tools = [...]
        self.agent = create_tool_calling_agent(...)
        self.executor = AgentExecutor(...)

    async def process_message(self, message, context):
        # Manual history formatting...
        return await self.executor.ainvoke(...)

AgentRegistry.register(MyAgent())
```

**After:**
```python
@agent(name="my_agent", description="desc")
class MyAgent(BaseAgent):
    def configure(self):
        self.add_tool(MyTool())
        self.set_system_prompt("You are a helpful assistant.")
```
