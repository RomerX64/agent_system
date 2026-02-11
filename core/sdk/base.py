"""
Enhanced BaseAgent - Core of the Agent SDK.

Provides automatic executor creation, tool bridging, error handling,
event emission, and standardized logging for all agents.
"""
import logging
import time
import os
from typing import Any, Dict, List, Optional

from app.pc.services.providers.llm_provider import get_chat_llm_with_fallback
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import StructuredTool
from langchain.agents import create_openai_tools_agent, AgentExecutor
from langchain_core.messages import HumanMessage, AIMessage

logger = logging.getLogger(__name__)

# Default system prompt when none is provided
_DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful assistant. Answer user questions accurately and concisely."
)


def _resolve_model(decorator_model: Optional[str] = None) -> str:
    """
    Resolve the LLM model to use with precedence:
    decorator/configure param → env DEFAULT_LLM_MODEL → "gpt-4o-mini"
    """
    if decorator_model:
        return decorator_model
    return os.environ.get("DEFAULT_LLM_MODEL", "gpt-4o-mini")


def _bridge_legacy_tool(tool) -> StructuredTool:
    """
    Bridge a legacy ITool-compatible object to a LangChain StructuredTool.

    Accepts any object with `name`, `description`, and async `execute()` method.
    """
    if isinstance(tool, StructuredTool):
        return tool

    if not (hasattr(tool, 'name') and hasattr(tool, 'description') and hasattr(tool, 'execute')):
        raise TypeError(
            f"Tool {tool} must be a StructuredTool or have 'name', 'description', and 'execute' attributes."
        )

    logger.debug(f"Bridging legacy tool '{tool.name}' to StructuredTool")

    # Capture tool reference for the closure
    async def wrapper(**kwargs):
        return await tool.execute(**kwargs)

    return StructuredTool.from_function(
        func=None,
        coroutine=wrapper,
        name=tool.name,
        description=tool.description,
    )


class BaseAgent:
    """
    Enhanced base class for agents.

    Handles common setup: LLM initialization, tool bridging, executor creation,
    error handling, logging, and event emission.

    Usage::

        from core.sdk import agent, BaseAgent

        @agent(name="my_agent", description="Does things")
        class MyAgent(BaseAgent):
            def configure(self):
                self.add_tool(my_structured_tool)
                self.set_system_prompt("You are a specialist.")
    """

    # Class-level defaults
    name: str = ""
    description: str = ""

    def __init__(
        self,
        name: str = "",
        description: str = "",
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_iterations: int = 5,
        verbose: bool = True,
    ):
        self.name = name or self.__class__.name or self.__class__.__name__
        self.description = description or self.__class__.description or ""
        self._model_name = model
        self._temperature = temperature
        self._max_iterations = max_iterations
        self._verbose = verbose

        # Internal state
        self._tools: List[StructuredTool] = []
        self._system_prompt: str = _DEFAULT_SYSTEM_PROMPT
        self._llm = None
        self._executor: Optional[AgentExecutor] = None
        self._built = False

        # Call user-defined configuration
        self.configure()

        # Build the executor
        self._build()

    # -------------------------------------------------------------------------
    # Public API — Override in subclass
    # -------------------------------------------------------------------------

    def configure(self):
        """
        Override this method to configure the agent.

        Use ``self.add_tool()`` and ``self.set_system_prompt()`` here.
        """
        pass

    # -------------------------------------------------------------------------
    # Public API — Configuration helpers
    # -------------------------------------------------------------------------

    def add_tool(self, tool) -> None:
        """
        Add a tool to the agent.

        Accepts:
        - LangChain ``StructuredTool`` (preferred)
        - Legacy ITool-compatible objects (auto-bridged)
        """
        bridged = _bridge_legacy_tool(tool)
        self._tools.append(bridged)

    def set_system_prompt(self, prompt: str) -> None:
        """Set the system prompt for this agent."""
        self._system_prompt = prompt

    def set_model(self, model: str) -> None:
        """Override the LLM model. Must be called inside ``configure()``."""
        self._model_name = model

    @property
    def tools(self) -> List[StructuredTool]:
        """Return the list of configured tools."""
        return self._tools

    # -------------------------------------------------------------------------
    # Internal — Build the executor
    # -------------------------------------------------------------------------

    def _build(self) -> None:
        """
        Create the LangChain AgentExecutor from configured state.
        Called automatically after ``configure()``.
        """
        resolved_model = _resolve_model(self._model_name)
        self._llm = get_chat_llm_with_fallback(model=resolved_model, temperature=self._temperature)

        prompt = ChatPromptTemplate.from_messages([
            ("system", self._system_prompt),
            ("placeholder", "{chat_history}"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])

        if self._tools:
            agent = create_openai_tools_agent(self._llm, self._tools, prompt)
            self._executor = AgentExecutor(
                agent=agent,
                tools=self._tools,
                verbose=self._verbose,
                max_iterations=self._max_iterations,
                handle_parsing_errors=True,
            )
        else:
            # Agent without tools — use LLM chain directly
            self._executor = prompt | self._llm

        self._built = True
        logger.info(
            f"Agent '{self.name}' built: model={resolved_model}, "
            f"tools={[t.name for t in self._tools]}"
        )

    # -------------------------------------------------------------------------
    # Public API — Message processing
    # -------------------------------------------------------------------------

    async def process_message(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        Process a user message with automatic error handling, logging, and events.

        Args:
            message: The user's input message.
            context: Optional dict with chat_history, sender_id, etc.

        Returns:
            The agent's response string.
        """
        start_time = time.time()
        context = context or {}

        # Format chat history
        chat_history = self._format_chat_history(context.get("chat_history", []))

        try:
            # Emit invocation event
            await self._emit_event("agent.invoked", {
                "agent_name": self.name,
                "message_preview": message[:100],
                "user_id": context.get("user_id"),
            })

            if isinstance(self._executor, AgentExecutor):
                result = await self._executor.ainvoke({
                    "input": message,
                    "chat_history": chat_history,
                })
                response = result.get("output", "I apologize, I couldn't process your request.")
            else:
                # Simple LLM chain (no tools)
                result = await self._executor.ainvoke({
                    "input": message,
                    "chat_history": chat_history,
                })
                response = result.content if hasattr(result, 'content') else str(result)

            duration = time.time() - start_time

            # Emit completion event
            await self._emit_event("agent.completed", {
                "agent_name": self.name,
                "duration_ms": round(duration * 1000, 2),
                "response_length": len(response),
            })

            logger.info(
                f"Agent '{self.name}' processed message in {duration:.2f}s "
                f"(response: {len(response)} chars)"
            )

            return response

        except Exception as e:
            duration = time.time() - start_time
            logger.error(f"Agent '{self.name}' error after {duration:.2f}s: {e}", exc_info=True)

            # Emit error event
            await self._emit_event("agent.error", {
                "agent_name": self.name,
                "error": str(e),
                "error_type": type(e).__name__,
                "duration_ms": round(duration * 1000, 2),
            })

            return "I encountered an error processing your request. Please try again."

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    @staticmethod
    def _format_chat_history(raw_history: list) -> list:
        """Convert raw chat history dicts to LangChain message tuples."""
        formatted = []
        for msg in raw_history:
            role = msg.get("role", "user") if isinstance(msg, dict) else "user"
            content = msg.get("content", "") if isinstance(msg, dict) else str(msg)
            if role == "user":
                formatted.append(("human", content))
            elif role == "assistant":
                formatted.append(("ai", content))
        return formatted

    @staticmethod
    async def _emit_event(event_type: str, data: dict) -> None:
        """Emit an event through the EventManager (best-effort, non-blocking)."""
        try:
            from core.events import get_event_manager
            em = get_event_manager()
            await em.publish("agents", event_type, data)
        except Exception:
            # Event emission must never break agent execution
            pass
