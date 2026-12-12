from langchain_classic.agents import AgentExecutor
from langchain_classic.agents.format_scratchpad.tools import format_to_tool_messages
from langchain_classic.agents.output_parsers.tools import parse_ai_message_to_tool_action
from langchain_core.agents import AgentFinish
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from .context import budget, serialize
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from src.config.settings import PROMPT_VERSION
from .prompt_loader import load_prompts
from .tools import transfer_loan, get_user_count, check_user_ooo, check_user_loans, set_user_ooo, llm


def _parse_reply(message):
    # Streamed replies store parsed calls on AIMessage.tool_calls.
    if message.invalid_tool_calls:
        raise OutputParserException("Invalid tool arguments")
    reply = parse_ai_message_to_tool_action(message)
    if isinstance(reply, AgentFinish):
        return AgentFinish(return_values={"output": message.text.strip()}, log=message.text)
    if len(reply) != 1:
        raise OutputParserException("Expected one tool call at a time")
    return reply[0]


def create_agent():
    """Create and configure the LangChain agent."""
    prompts = load_prompts(PROMPT_VERSION)
    chat_prompt = ChatPromptTemplate.from_messages([
        ("system", prompts["system"]),
        MessagesPlaceholder("chat_history", optional=True),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    tools_list = [transfer_loan, get_user_count, check_user_ooo, check_user_loans, set_user_ooo]

    schemas = [convert_to_openai_tool(t) for t in tools_list]
    tool_tokens = budget.count(serialize(schemas))

    def prepare_prompt(data):
        # Each iteration can add tool calls and observations to the scratchpad.
        scratchpad = format_to_tool_messages(data["intermediate_steps"])
        username = data.get("reference_username")
        reference = f"Last verified username: {username}." if username else ""
        fields = {"input": data["input"], "reference": reference, "agent_scratchpad": scratchpad}
        required = chat_prompt.format_messages(**fields)
        history = budget.select_history(data.get("chat_history", []), required, tool_tokens)
        return {**fields, "chat_history": history}

    # Keep status checks and dependent transfers sequential.
    agent = (
        RunnableLambda(prepare_prompt)
        | chat_prompt
        | llm.bind(tools=schemas, parallel_tool_calls=False)
        | _parse_reply
    )

    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools_list,
        handle_parsing_errors=True,
        max_iterations=3,
        return_intermediate_steps=True,
    )

    return agent_executor
