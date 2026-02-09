"""
Agent SDK — Simplified agent creation and registration.

Usage::

    from core.sdk import agent, BaseAgent

    @agent(name="my_agent", description="Does things")
    class MyAgent(BaseAgent):
        def configure(self):
            self.add_tool(my_tool)
            self.set_system_prompt("You are a specialist.")
"""
from core.sdk.base import BaseAgent
from core.sdk.decorator import agent
from core.sdk.discovery import discover_agents, discover_legacy_agents

__all__ = [
    "BaseAgent",
    "agent",
    "discover_agents",
    "discover_legacy_agents",
]
