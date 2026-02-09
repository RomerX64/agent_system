"""
Agent Registry and legacy BaseAgent.

.. deprecated::
    The ``BaseAgent`` in this module is deprecated.
    Use ``from core.sdk import BaseAgent`` instead.
"""
import warnings
from typing import Any, Dict, List, Optional, Type
from core.abstraction.interfaces import IAgent, ITool


class BaseAgent:
    """
    Legacy base class for agents.

    .. deprecated::
        Use ``core.sdk.BaseAgent`` instead for new agents.
    """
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
    _agents: Dict[str, Any] = {}

    @classmethod
    def register(cls, agent) -> None:
        cls._agents[agent.name] = agent

    @classmethod
    def get(cls, name: str) -> Optional[Any]:
        return cls._agents.get(name)

    @classmethod
    def list_agents(cls) -> list:
        return list(cls._agents.values())

    @classmethod
    def clear(cls) -> None:
        """Clear all registered agents. Useful for testing."""
        cls._agents = {}
