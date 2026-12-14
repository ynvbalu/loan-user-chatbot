import logging
import re
from functools import lru_cache

from langchain_classic.agents import AgentExecutor
from langchain_classic.agents.format_scratchpad.tools import format_to_tool_messages
from langchain_classic.agents.output_parsers.tools import parse_ai_message_to_tool_action
from langchain_core.agents import AgentAction, AgentFinish
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from .context import budget, serialize
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from src.config import settings
from src.config.settings import AGENT_MAX_ITERATIONS, PROMPT_VERSION
from .policy_tool import is_policy_request, search_loan_policies
from .prompt_loader import load_prompts
from .skills import SkillError, discover_skills, select_skills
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
        ("system", prompts["system"] + "\n{skills}"),
        MessagesPlaceholder("chat_history", optional=True),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    tools_list = [transfer_loan, get_user_count, check_user_ooo, check_user_loans, set_user_ooo]

    registry = {tool.name: convert_to_openai_tool(tool) for tool in tools_list}
    skills = discover_skills(set(registry) | {search_loan_policies.name})
    # Policy routing is exclusive. Never advertise retrieval to the business model,
    # including through inherited follow-up skills.
    policy = tuple(s for s in skills if s.meta.name == "policy-intelligence")
    catalog = tuple(s for s in skills if s not in policy)
    policy_enabled = settings.RAG_ENABLED
    phrases = ()
    if policy_enabled:
        if len(policy) != 1 or policy[0].meta.allowed_tools != (search_loan_policies.name,):
            raise SkillError("Policy chat requires an exclusively read-only policy skill")
        tools_list.append(search_loan_policies)
        try:
            from src.rag.phrases import catalog as phrase_catalog
            phrases = phrase_catalog()
        except Exception as exc:
            logging.getLogger(__name__).warning("Policy phrase routing unavailable (%s)", type(exc).__name__)
    summary = "Available skills:\n" + "\n".join(
        f"- {s.meta.name} ({s.meta.version}): {s.meta.description}" for s in catalog
    )

    @lru_cache(maxsize=32)
    def pipeline(selected, read_only):
        # Reuse only immutable skill combinations. No user or session data is cached.
        names = {get_user_count.name}
        sections = [summary]
        for skill in selected:
            names.update(skill.meta.allowed_tools)
            sections.append(skill.instructions)
        names.discard(search_loan_policies.name)
        if read_only:
            names.difference_update({transfer_loan.name, set_user_ooo.name})
        instructions = "\n\n".join(sections)
        schemas = [schema for name, schema in registry.items() if name in names]
        tool_tokens = budget.count(serialize(schemas))

        def prepare_prompt(data):
            scratchpad = format_to_tool_messages(data["intermediate_steps"])
            username = data.get("reference_username")
            reference = f"Last verified username: {username}." if username else ""
            fields = {"input": data["input"], "reference": reference,
                      "agent_scratchpad": scratchpad, "skills": instructions}
            required = chat_prompt.format_messages(**fields)
            history = budget.select_history(data.get("chat_history", []), required, tool_tokens)
            return {**fields, "chat_history": history}

        def parse_allowed(message):
            action = _parse_reply(message)
            if not isinstance(action, AgentFinish) and action.tool not in names:
                return AgentFinish(
                    return_values={"output": "Please clarify the action and username."},
                    log="Tool outside the selected skills",
                )
            return action

        return (
            RunnableLambda(prepare_prompt)
            | chat_prompt
            | llm.bind(tools=schemas, parallel_tool_calls=False)
            | parse_allowed
        )

    def route(data):
        text = data["input"]
        if is_policy_request(text, policy):
            if not policy_enabled:
                return AgentFinish(return_values={"output": "Policy search is disabled. No changes were made."},
                                   log="Policy search disabled")
            # The answer generator already uses a model. No planning or rewriting
            # call may change the question or turn evidence into an action.
            return AgentAction(tool=search_loan_policies.name, tool_input={"input_str": text}, log="")
        selected = select_skills(catalog, text)
        if phrases and not selected:
            from src.rag.phrases import find
            phrase = find(text, phrases)
            if phrase:
                return AgentAction(tool=search_loan_policies.name,
                                   tool_input={"input_str": text, "copied": True}, log="")
        history = data.get("chat_history", [])
        if not selected and len(history) >= 2 and re.fullmatch(
            r"(?:what about|how about|and|how many)(?: [\w.-]+)?[?!.]?", text.strip(), re.I
        ):
            # A short follow-up can inherit a lookup topic, never a write permission.
            return pipeline(select_skills(catalog, history[-2].content), read_only=True)
        return pipeline(selected, read_only=False)

    agent_executor = AgentExecutor(
        agent=RunnableLambda(route),
        tools=tools_list,
        handle_parsing_errors="Invalid tool call. Provide one valid tool call.",
        max_iterations=AGENT_MAX_ITERATIONS,
        return_intermediate_steps=True,
    )

    return agent_executor
