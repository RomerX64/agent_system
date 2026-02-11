from typing import List, Literal, Optional, Sequence, Union
from typing_extensions import TypedDict

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain.output_parsers.openai_functions import JsonOutputFunctionsParser
from langchain_core.utils.function_calling import convert_to_openai_function

from core.agents.registry import AgentRegistry

# Type for the state of the graph
class AgentState(TypedDict):
    messages: Sequence[BaseMessage]
    next: str

def create_supervisor_chain(llm: BaseChatModel):
    """
    Creates the supervisor chain that decides which agent to call next.
    """
    options = ["FINISH"] + [agent.name for agent in AgentRegistry.list_agents()]

    function_def = {
        "name": "route",
        "description": "Select the next role.",
        "parameters": {
            "title": "routeSchema",
            "type": "object",
            "properties": {
                "next": {
                    "title": "Next Role",
                    "anyOf": [
                        {"enum": options},
                    ],
                }
            },
            "required": ["next"],
        },
    }

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "You are a supervisor tasked with managing a conversation between the following workers: {members}. Given the following user request, respond with the worker to act next. Each worker will perform a task and respond with their results. When finished, respond with FINISH."),
            MessagesPlaceholder(variable_name="messages"),
            (
                "system",
                "Given the conversation above, who should act next? Select one of: {options}",
            ),
        ]
    ).partial(options=str(options), members=", ".join([a.name for a in AgentRegistry.list_agents()]))

    return (
        prompt
        | llm.bind_functions(functions=[function_def], function_call="route")
        | JsonOutputFunctionsParser()
    )
