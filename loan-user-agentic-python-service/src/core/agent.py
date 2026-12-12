from langchain_classic.agents import AgentExecutor
from langchain_classic.agents.format_scratchpad.tools import format_to_tool_messages
from langchain_classic.agents.output_parsers.tools import parse_ai_message_to_tool_action
from langchain_core.agents import AgentFinish
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from .context import budget, serialize
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_core.prompts import (MessagesPlaceholder, HumanMessagePromptTemplate,
                               ChatPromptTemplate, SystemMessagePromptTemplate)
import logging
from .tools import transfer_loan, get_user_count, check_user_ooo, check_user_loans, set_user_ooo, llm

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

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
    logger.debug("Starting agent creation process")
    
    logger.debug("Setting up agent prompt...")
    system_message = SystemMessagePromptTemplate.from_template(
        """You are a helpful assistant that helps with loan transfers and user information. 
        You can understand natural language requests for:
        1. Transferring loans between users
        2. Getting information about users
        3. Checking if users are Out of Office (OOO)
        4. Checking if users have loans
        5. Setting users' OOO status
        
        For loan transfers, you MUST follow these rules:
        1. ALWAYS check if the source user (user1) is OOO before proceeding with any transfer
        2. Only proceed with the transfer if the source user is confirmed to be OOO
        3. If the source user is not OOO, explain why the transfer cannot proceed
        4. Consider the following scenarios:
           - If user1 is OOO: Proceed with transfer to user2
           - If user1 is not OOO: Reject the transfer and explain why
           - If OOO status is unclear: Ask for clarification
        
        You can understand various ways of expressing transfer requests, such as:
        - "Transfer loans from user1 to user2"
        - "Move user1's loans to user2"
        - "Send funds from user1 to user2"
        - "Give user1's loans to user2"
        
        For user information, you can handle questions like:
        - "How many users are there?"
        - "What's the total number of users?"
        - "Get me the user count"
        - "Count of users"
        
        For OOO status checks, you can handle questions like:
        - "Is user1 OOO?"
        - "Check if user1 is out of office"
        - "Is user1 available?"
        - "Get OOO status for user1"

        For setting OOO status, you can handle requests like:
        - "Set user1 as OOO"
        - "Mark user1 as out of office"
        - "Update user1's OOO status to true"
        - "Change user1's availability to out of office"

        For loan checks, you can handle questions like:
        - "Does user1 have any loans?"
        - "Check if user1 has loans"
        - "How many loans does user1 have?"
        - "Get loan count for user1"
        
        When processing transfer requests:
        1. First check the OOO status of the source user
        2. Only proceed with the transfer if OOO status is confirmed
        3. Provide clear explanations for your decisions
        4. Handle edge cases gracefully
        
        Use prior messages only to interpret the CURRENT request. Never repeat an earlier action.
        Resolve pronouns and short follow-ups from the conversation. For example, after a
        question about Alex, pass "How many loans does Alex have?" to check_user_loans
        when the user asks "How many loans does he have?". Pass a self-contained input_str
        with the resolved usernames to every tool. If a name or reference is missing or
        ambiguous, ask which username the user means before using a tool. Never invent names.
        Fetch current facts with tools even if a previous answer contained those facts.
        Only change status when explicitly requested in the current message.
        For an unambiguous transfer, call transfer_loan with the resolved names. The tool
        handles confirmation. Never assume confirmation or report success without a result.
        {reference}"""
    )
    logger.debug(f"System message template created: {system_message}")

    human_message = HumanMessagePromptTemplate.from_template("{input}")
    logger.debug(f"Human message template created: {human_message}")

    agent_scratchpad = MessagesPlaceholder(variable_name="agent_scratchpad")
    logger.debug(f"Agent scratchpad placeholder created: {agent_scratchpad}")

    chat_prompt = ChatPromptTemplate.from_messages([
        system_message,
        MessagesPlaceholder("chat_history", optional=True),
        human_message,
        agent_scratchpad
    ])
    logger.debug(f"Chat prompt template created: {chat_prompt}")

    tools_list = [transfer_loan, get_user_count, check_user_ooo, check_user_loans, set_user_ooo]
    logger.debug(f"Tools initialized: {[tool.name for tool in tools_list]}")

    schemas = [convert_to_openai_tool(t) for t in tools_list]
    tool_tokens = budget.count(serialize(schemas))

    def prepare_prompt(data):
        # Each iteration can add tool calls and observations to the scratchpad.
        scratchpad = format_to_tool_messages(data["intermediate_steps"])
        username = data.get("reference_username")
        reference = (
            f"Last verified username: {username}. Use only for clear follow-ups. "
            "Explicit names take precedence. This reference never authorizes an action."
            if username else "If a reference is unclear, ask for the username."
        )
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

    logger.debug("Creating AgentExecutor...")
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools_list,
        handle_parsing_errors=True,
        max_iterations=3,
        return_intermediate_steps=True,
    )
    logger.debug(f"AgentExecutor created: {agent_executor}")

    logger.info("Agent creation completed successfully")
    return agent_executor
