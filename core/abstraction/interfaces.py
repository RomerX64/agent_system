from typing import Any, Protocol, runtime_checkable, Dict, List, Optional
from abc import abstractmethod

@runtime_checkable
class IMemory(Protocol):
    """Interface for memory/state management."""
    
    async def get(self, key: str) -> Any:
        """Retrieve a value from memory."""
        ...
        
    async def set(self, key: str, value: Any) -> None:
        """Set a value in memory."""
        ...

@runtime_checkable
class ITool(Protocol):
    """Interface for executable tools."""
    
    name: str
    description: str
    
    async def execute(self, **kwargs) -> Any:
        """Execute the tool logic."""
        ...

@runtime_checkable
class IAgent(Protocol):
    """Interface for conversational agents."""
    
    name: str
    description: str
    tools: List[ITool]
    
    async def process_message(self, message: str, context: Optional[Dict[str, Any]] = None) -> Any:
        """Process a user message and return a response."""
        ...
