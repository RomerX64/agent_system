"""
RAG Agent — Primary agent for Retrieval Augmented Generation.
Uses Qdrant for knowledge base search and LangChain for orchestration.
"""
from core.sdk import agent, BaseAgent
from app.client.tools.rag_tools import SearchKnowledgeBase


@agent(
    name="rag_agent",
    description=(
        "Primary agent that answers questions using RAG (Retrieval Augmented Generation). "
        "Searches the knowledge base and generates informed responses."
    ),
)
class RAGAgent(BaseAgent):
    """
    Primary RAG (Retrieval Augmented Generation) Agent.

    This is the main agent for the system. It searches the knowledge base
    to answer user questions using semantic search and LLM generation.
    """

    def configure(self):
        # Add the RAG search tool (legacy ITool, auto-bridged to StructuredTool)
        self.add_tool(SearchKnowledgeBase())

        # Default configuration
        default_prompt = (
            "You are an intelligent assistant powered by RAG (Retrieval Augmented Generation).\n\n"
            "Your capabilities:\n"
            "1. Search the knowledge base to find relevant information\n"
            "2. Synthesize information from multiple sources\n"
            "3. Provide accurate, well-informed answers\n\n"
            "Guidelines:\n"
            "- ALWAYS use the search_knowledge_base tool to find information before answering\n"
            "- If the search returns no results, acknowledge that you don't have information on that topic\n"
            "- Cite the sources when providing information from the knowledge base\n"
            "- Be helpful, clear, and concise in your responses\n"
            "- If you're unsure, say so rather than making things up\n\n"
            "Remember: Your knowledge comes from the search results. Always search first!"
        )
        self.set_system_prompt(default_prompt)
        
        # TODO: Load from AgentConfig DB table dynamically
        # This requires an async context or a sync DB connection

