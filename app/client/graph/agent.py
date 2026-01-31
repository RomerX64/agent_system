from typing import Any, Dict, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig
from langchain.agents import create_tool_calling_agent, AgentExecutor

from core.agents.registry import BaseAgent, AgentRegistry
from app.client.tools.reservation_tools import (
    CheckAvailability, CreateReservation, GetMyReservations, CancelReservation
)

class RestaurantAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="restaurant_agent",
            description="Handles restaurant table reservations, checks availability, and creates bookings."
        )
        # Initialize Tools
        self.lc_tools = [
            CheckAvailability(), 
            CreateReservation(), 
            GetMyReservations(), 
            CancelReservation()
        ]
        
        # Configure LLM
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

        # Create Agent Chain
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful restaurant booking assistant. "
                       "Use the provided tools to check availability and make reservations. "
                       "Always confirm the details before booking. "
                       "If you don't have enough info, ask the user politely."),
            ("placeholder", "{chat_history}"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])
        
        # We adapt our ITool to LangChain tools logic
        # Since ITool in this project wraps functionality, we need to bridge it if LangChain expects "StructuredTool"
        # For simplicity in this reference, we will assume ITool follows a structure compatible 
        # OR we create simple callables for LangChain.
        
        # Bridging ITool to LangChain StructuredTool
        from langchain_core.tools import StructuredTool
        
        self.bound_tools = []
        for tool in self.lc_tools:
            # We wrap the execute method. 
            # Note: A robust implementation would parse the signature properly.
            # Here we trust the type hints on execute match what LangChain expects or we manually define args.
            
            # Simple wrapper to make it a LangChain Tool
            def make_safe_execute(t):
                async def wrapper(*args, **kwargs):
                    return await t.execute(*args, **kwargs)
                return wrapper

            st = StructuredTool.from_function(
                func=None,
                coroutine=make_safe_execute(tool),
                name=tool.name,
                description=tool.description
            )
            self.bound_tools.append(st)

        agent = create_tool_calling_agent(self.llm, self.bound_tools, prompt)
        self.agent_executor = AgentExecutor(agent=agent, tools=self.bound_tools, verbose=True)

    async def process_message(self, message: str, context: Optional[Dict[str, Any]] = None) -> Any:
        """
        Processes a generic textual message using the internal LangChain agent.
        """
        # We assume context provides chat_history if needed, 
        # but for this simple version we'll just pass empty history or manage it externally.
        chat_history = context.get("chat_history", []) if context else []
        
        result = await self.agent_executor.ainvoke({
            "input": message,
            "chat_history": chat_history
        })
        
        return result["output"]

# Explicitly register the agent
AgentRegistry.register(RestaurantAgent())
