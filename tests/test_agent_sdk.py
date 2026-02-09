"""
Tests for the Agent SDK — core/sdk package.

Tests the @agent decorator, BaseAgent, tool bridging, and discovery.
"""
import asyncio
import os
import sys
import tempfile
import pytest
from unittest.mock import patch, AsyncMock, MagicMock

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.agents.registry import AgentRegistry


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture(autouse=True)
def clean_registry():
    """Clear the agent registry before and after each test."""
    AgentRegistry.clear()
    yield
    AgentRegistry.clear()


# =============================================================================
# Test: @agent decorator registration
# =============================================================================

class TestAgentDecorator:
    """Tests for the @agent decorator."""

    @patch("core.sdk.base.ChatOpenAI")
    def test_decorator_registers_agent(self, mock_llm):
        """@agent should auto-register the agent in AgentRegistry."""
        from core.sdk import agent, BaseAgent

        @agent(name="test_agent", description="A test agent")
        class TestAgent(BaseAgent):
            def configure(self):
                self.set_system_prompt("Test prompt")

        # Agent should be registered
        registered = AgentRegistry.get("test_agent")
        assert registered is not None
        assert registered.name == "test_agent"
        assert registered.description == "A test agent"

    @patch("core.sdk.base.ChatOpenAI")
    def test_decorator_rejects_non_base_agent(self, mock_llm):
        """@agent should reject classes that don't inherit from BaseAgent."""
        from core.sdk import agent

        with pytest.raises(TypeError, match="inherit from BaseAgent"):
            @agent(name="bad_agent", description="Bad agent")
            class BadAgent:
                pass

    @patch("core.sdk.base.ChatOpenAI")
    def test_multiple_agents_register(self, mock_llm):
        """Multiple @agent decorated classes should all register."""
        from core.sdk import agent, BaseAgent

        @agent(name="agent_a", description="Agent A")
        class AgentA(BaseAgent):
            pass

        @agent(name="agent_b", description="Agent B")
        class AgentB(BaseAgent):
            pass

        assert AgentRegistry.get("agent_a") is not None
        assert AgentRegistry.get("agent_b") is not None
        assert len(AgentRegistry.list_agents()) == 2


# =============================================================================
# Test: BaseAgent
# =============================================================================

class TestBaseAgent:
    """Tests for the enhanced BaseAgent."""

    @patch("core.sdk.base.ChatOpenAI")
    def test_base_agent_default_prompt(self, mock_llm):
        """BaseAgent should have a default system prompt."""
        from core.sdk.base import BaseAgent

        agent = BaseAgent(name="test", description="test desc")
        assert "helpful assistant" in agent._system_prompt.lower()

    @patch("core.sdk.base.ChatOpenAI")
    def test_base_agent_custom_prompt(self, mock_llm):
        """set_system_prompt should override the default."""
        from core.sdk.base import BaseAgent

        class CustomAgent(BaseAgent):
            def configure(self):
                self.set_system_prompt("Custom prompt here")

        agent = CustomAgent(name="custom", description="custom")
        assert agent._system_prompt == "Custom prompt here"

    @patch("core.sdk.base.AgentExecutor")
    @patch("core.sdk.base.create_openai_tools_agent")
    @patch("core.sdk.base.ChatOpenAI")
    def test_add_structured_tool(self, mock_llm, mock_create_agent, mock_executor):
        """add_tool should accept a StructuredTool directly."""
        from core.sdk.base import BaseAgent
        from langchain_core.tools import StructuredTool

        async def dummy_tool(query: str) -> str:
            return "result"

        tool = StructuredTool.from_function(
            func=None,
            coroutine=dummy_tool,
            name="dummy",
            description="A dummy tool",
        )

        class ToolAgent(BaseAgent):
            def configure(self):
                self.add_tool(tool)

        agent = ToolAgent(name="tool_agent", description="test")
        assert len(agent.tools) == 1
        assert agent.tools[0].name == "dummy"
        assert "A dummy tool" in agent.tools[0].description

    @patch("core.sdk.base.AgentExecutor")
    @patch("core.sdk.base.create_openai_tools_agent")
    @patch("core.sdk.base.ChatOpenAI")
    def test_add_legacy_tool(self, mock_llm, mock_create_agent, mock_executor):
        """add_tool should bridge a legacy ITool-compatible object."""
        from core.sdk.base import BaseAgent

        class LegacyTool:
            name = "legacy_tool"
            description = "A legacy tool"

            async def execute(self, query: str) -> str:
                return "legacy result"

        class LegacyAgent(BaseAgent):
            def configure(self):
                self.add_tool(LegacyTool())

        agent = LegacyAgent(name="legacy_agent", description="test")
        assert len(agent.tools) == 1
        assert agent.tools[0].name == "legacy_tool"
        assert "A legacy tool" in agent.tools[0].description

    @patch("core.sdk.base.ChatOpenAI")
    def test_set_model(self, mock_llm):
        """set_model should override the model used."""
        from core.sdk.base import BaseAgent

        class ModelAgent(BaseAgent):
            def configure(self):
                self.set_model("gpt-4o")

        agent = ModelAgent(name="model_agent", description="test")
        assert agent._model_name == "gpt-4o"

    @patch("core.sdk.base.ChatOpenAI")
    def test_model_env_fallback(self, mock_llm):
        """Model should fall back to env var DEFAULT_LLM_MODEL."""
        from core.sdk.base import _resolve_model

        with patch.dict(os.environ, {"DEFAULT_LLM_MODEL": "gpt-4-turbo"}):
            assert _resolve_model(None) == "gpt-4-turbo"

        # Without env var, should default to gpt-4o-mini
        saved = os.environ.pop("DEFAULT_LLM_MODEL", None)
        try:
            assert _resolve_model(None) == "gpt-4o-mini"
        finally:
            if saved is not None:
                os.environ["DEFAULT_LLM_MODEL"] = saved


# =============================================================================
# Test: Tool Bridging
# =============================================================================

class TestToolBridging:
    """Tests for ITool → StructuredTool bridging."""

    def test_bridge_rejects_invalid_tool(self):
        """Bridge should reject objects without required attributes."""
        from core.sdk.base import _bridge_legacy_tool

        with pytest.raises(TypeError, match="must be a StructuredTool"):
            _bridge_legacy_tool(object())

    def test_bridge_passes_through_structured_tool(self):
        """Bridge should pass through StructuredTool instances unchanged."""
        from core.sdk.base import _bridge_legacy_tool
        from langchain_core.tools import StructuredTool

        async def dummy(query: str) -> str:
            return "hi"

        tool = StructuredTool.from_function(
            func=None, coroutine=dummy, name="st", description="desc"
        )
        result = _bridge_legacy_tool(tool)
        assert result is tool  # Same instance

    def test_bridge_converts_legacy_tool(self):
        """Bridge should convert legacy tool to StructuredTool."""
        from core.sdk.base import _bridge_legacy_tool
        from langchain_core.tools import StructuredTool

        class Legacy:
            name = "my_tool"
            description = "Does things"
            async def execute(self, x: str) -> str:
                return x

        result = _bridge_legacy_tool(Legacy())
        assert isinstance(result, StructuredTool)
        assert result.name == "my_tool"
        assert "Does things" in result.description


# =============================================================================
# Test: AgentRegistry.clear()
# =============================================================================

class TestRegistryClear:
    """Tests for registry utilities."""

    def test_clear_removes_all_agents(self):
        """clear() should remove all registered agents."""
        # Register a dummy
        class DummyAgent:
            name = "dummy"

        AgentRegistry.register(DummyAgent())
        assert len(AgentRegistry.list_agents()) == 1

        AgentRegistry.clear()
        assert len(AgentRegistry.list_agents()) == 0
