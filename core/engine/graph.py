"""
LangGraph State Graph Builder - Multi-agent orchestration.
Builds and compiles the workflow with supervisor-based routing.
"""
import functools
import operator
from typing import Sequence, TypedDict, Annotated, List, Union, Optional, Dict, Any

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, FunctionMessage
from app.pc.services.providers.llm_provider import get_chat_llm_with_fallback
from langgraph.graph import StateGraph, END

from core.engine.supervisor import create_supervisor_chain, AgentState
from core.agents.registry import AgentRegistry
from langgraph.checkpoint.base import BaseCheckpointSaver


# =============================================================================
# GRAPH STATE - Extended with context for advanced orchestration
# =============================================================================

class GraphState(TypedDict):
    """
    State carried through the LangGraph workflow.

    Attributes:
        messages: Conversation history (appends via reducer)
        next: Next agent to call or "FINISH"
        user_id: User identifier for personalization
        conversation_id: Unique conversation thread ID
        channel: Channel type (whatsapp, telegram, web, call)
        context: Additional context data (metadata, preferences, etc.)
    """
    messages: Annotated[Sequence[BaseMessage], operator.add]
    next: str
    user_id: Optional[str]
    conversation_id: Optional[str]
    channel: Optional[str]
    context: Optional[Dict[str, Any]]


async def get_graph(checkpointer: BaseCheckpointSaver = None):
    """
    Builds and returns the compiled LangGraph workflow.

    The workflow follows a supervisor pattern:
    1. Supervisor receives message and decides which agent to call
    2. Agent processes the request and returns result
    3. Supervisor evaluates if task is complete or another agent needed
    4. Repeat until FINISH

    Args:
        checkpointer: The persistence layer to use for state (PostgreSQL).
                     If None, state is ephemeral.

    Returns:
        Compiled LangGraph workflow
    """
    # Initialize LLM for supervisor
    llm = get_chat_llm_with_fallback(model="gpt-4o-mini", temperature=0)

    # 1. Create Supervisor Chain
    supervisor_chain = create_supervisor_chain(llm)

    # 2. Build Graph
    workflow = StateGraph(GraphState)

    # Add Supervisor Node
    async def supervisor_node(state: GraphState):
        """Supervisor decides which agent to call next."""
        result = await supervisor_chain.ainvoke({"messages": state["messages"]})
        return {"next": result.get("next", "FINISH")}

    workflow.add_node("supervisor", supervisor_node)

    # Add Agent Nodes
    agents = AgentRegistry.list_agents()

    if not agents:
        # Log warning if no agents registered
        import logging
        logging.warning("No agents registered in AgentRegistry!")

    for agent in agents:
        # Create a node function for each agent
        async def agent_node(state: GraphState, agent=agent):
            """
            Agent processing node.
            Receives state, processes last message, returns response.
            """
            # Get the last user message
            last_message = state["messages"][-1]
            if isinstance(last_message, HumanMessage):
                content = last_message.content
            else:
                content = str(last_message.content) if hasattr(last_message, 'content') else str(last_message)

            # Build context from state
            context = {
                "user_id": state.get("user_id"),
                "conversation_id": state.get("conversation_id"),
                "channel": state.get("channel"),
                "chat_history": [
                    {"role": "user" if isinstance(m, HumanMessage) else "assistant", "content": m.content}
                    for m in state.get("messages", [])[:-1]  # Exclude current message
                ],
                **(state.get("context") or {})
            }

            # Call agent
            response = await agent.process_message(content, context)

            # Return as AIMessage to append to history
            return {"messages": [AIMessage(content=str(response))]}

        workflow.add_node(agent.name, agent_node)

    # 3. Define Edges
    member_names = [a.name for a in agents]

    for member in member_names:
        # After a worker finishes, go back to supervisor
        workflow.add_edge(member, "supervisor")

    # Supervisor decides next step via conditional edges
    conditional_map = {k: k for k in member_names}
    conditional_map["FINISH"] = END

    workflow.add_conditional_edges(
        "supervisor",
        lambda x: x.get("next", "FINISH"),
        conditional_map
    )

    # Entry Point
    workflow.set_entry_point("supervisor")

    # Compile with checkpointer for state persistence
    return workflow.compile(checkpointer=checkpointer)
