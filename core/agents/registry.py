from typing import Any, Dict, List, Optional, Type
from core.abstraction.interfaces import IAgent, ITool

class BaseAgent:
    """Abstract base class for agents."""
    name: str
    description: str
    tools: List[ITool] = []
    
    def __init__(self, name: str, description: str, tools: Optional[List[ITool]] = None):
        self.name = name
        self.description = description
        if tools:
            self.tools = tools
            
    async def process_message(self, message: str, context: Optional[Dict[str, Any]] = None) -> Any:
        raise NotImplementedError("Agents must implement process_message")

class AgentRegistry:
    """Registry to keep track of available agents."""
    _agents: Dict[str, IAgent] = {}
    
    @classmethod
    def register(cls, agent: IAgent):
        cls._agents[agent.name] = agent
        
    @classmethod
    def get(cls, name: str) -> Optional[IAgent]:
        return cls._agents.get(name)
        
    @classmethod
    def list_agents(cls) -> List[IAgent]:
        return list(cls._agents.values())
