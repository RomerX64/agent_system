import functools
import operator
from typing import Sequence, TypedDict, Annotated, List, Union

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, FunctionMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

from core.engine.supervisor import create_supervisor_chain, AgentState
from core.agents.registry import AgentRegistry
from langgraph.checkpoint.base import BaseCheckpointSaver

# Define the state with reducer to append messages
class GraphState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    next: str

async def get_graph(checkpointer: BaseCheckpointSaver):
    """
    Builds and returns the compiled LangGraph workflow.
    Args:
        checkpointer: The persistence layer to use for the graph.
    """
    # Initialize LLM
    llm = ChatOpenAI(model="gpt-4o-mini") # TODO: Configurable
    
    # 1. Create Supervisor
    supervisor_chain = create_supervisor_chain(llm)
    
    # 2. Build Graph
    workflow = StateGraph(GraphState)
    
    # Add Supervisor Node
    workflow.add_node("supervisor", supervisor_chain)
    
    # Add Agent Nodes
    agents = AgentRegistry.list_agents()
    if not agents:
        # Fallback if no agents registered yet
        pass 
        
    for agent in agents:
        # Create a node function for each agent
        async def agent_node(state, agent=agent):
            # Agent processing logic
            last_message = state["messages"][-1]
            if isinstance(last_message, HumanMessage):
                content = last_message.content
            else:
                content = str(last_message)
                
            response = await agent.process_message(content)
            return {"messages": [AIMessage(content=str(response))]}
            
        workflow.add_node(agent.name, agent_node)
    
    # 3. Define Edges
    member_names = [a.name for a in agents]
    
    for member in member_names:
        # After a worker finishes, go back to supervisor
        workflow.add_edge(member, "supervisor")

    # Supervisor decides next step
    conditional_map = {k: k for k in member_names}
    conditional_map["FINISH"] = END
    
    workflow.add_conditional_edges(
        "supervisor", 
        lambda x: x["next"], 
        conditional_map
    )
    
    # Entry Point
    workflow.set_entry_point("supervisor")
    
    return workflow.compile(checkpointer=checkpointer)
