"""
@agent decorator — Auto-registration of agents.

Usage::

    from core.sdk import agent, BaseAgent

    @agent(name="travel_agent", description="Handles travel bookings")
    class TravelAgent(BaseAgent):
        def configure(self):
            self.add_tool(search_flights)
            self.set_system_prompt("You are a travel assistant.")
"""
import logging
from typing import Optional

from core.agents.registry import AgentRegistry

logger = logging.getLogger(__name__)


def agent(
    name: str,
    description: str,
    model: Optional[str] = None,
    temperature: float = 0.3,
    auto_register: bool = True,
):
    """
    Decorator that configures and registers an agent class.

    Args:
        name: Unique agent name (used by supervisor routing).
        description: Human-readable description of the agent's purpose.
        model: LLM model override (default: resolved by BaseAgent).
        temperature: LLM temperature (default: 0.3).
        auto_register: Whether to auto-register in AgentRegistry (default: True).

    Returns:
        The decorated class with an auto-created and registered instance.
    """

    def decorator(cls):
        from core.sdk.base import BaseAgent

        if not issubclass(cls, BaseAgent):
            raise TypeError(
                f"@agent can only decorate classes that inherit from BaseAgent. "
                f"'{cls.__name__}' does not."
            )

        # Store metadata on the class
        cls._sdk_name = name
        cls._sdk_description = description
        cls._sdk_model = model
        cls._sdk_temperature = temperature

        # Override __init__ to inject SDK parameters
        original_init = cls.__init__

        def patched_init(self, *args, **kwargs):
            # Inject decorator params before calling original
            kwargs.setdefault("name", name)
            kwargs.setdefault("description", description)
            if model:
                kwargs.setdefault("model", model)
            kwargs.setdefault("temperature", temperature)

            # Call the base __init__ (which calls configure() + _build())
            BaseAgent.__init__(self, **kwargs)

        cls.__init__ = patched_init

        # Auto-instantiate and register
        if auto_register:
            try:
                instance = cls()
                AgentRegistry.register(instance)
                logger.info(
                    f"✅ Agent '{name}' registered via @agent decorator "
                    f"(class: {cls.__name__})"
                )
            except Exception as e:
                logger.error(
                    f"❌ Failed to auto-register agent '{name}' "
                    f"(class: {cls.__name__}): {e}"
                )
                raise

        return cls

    return decorator
