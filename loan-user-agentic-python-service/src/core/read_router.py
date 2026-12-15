"""Let the chat model select a read without giving it a path to a write."""

from langchain_core.agents import AgentAction, AgentFinish
from langchain_core.exceptions import ModelAuthenticationError
from langchain_core.messages import HumanMessage, SystemMessage

from .context import budget, serialize
from .memory import INDIRECT_REFERENCES, USER_LOOKUPS, current_turn
from .models import ChatResponse
from .prompt_loader import load_router_prompt
from .turn_deadline import remaining


_READS = {
    "search_loan_policies": "Look up training rules, capacity limits, procedures or documentation.",
    "check_user_ooo": "Check an employee's current availability or absence.",
    "check_user_loans": "Check an employee's actual loan assignments or loan count.",
    "get_user_count": "Count all users in the system.",
}
_ELIGIBILITY = "check_transfer_eligibility"


def _function(name: str, description: str) -> dict:
    parameters = {"type": "object", "properties": {}, "additionalProperties": False}
    if name == _ELIGIBILITY:
        parameters["properties"] = {key: {"type": "string"} for key in ("source", "destination")}
        parameters["required"] = ["source"]
    return {"type": "function", "function": {
        "name": name, "description": description, "parameters": parameters,
    }}


def _stop(*, error: bool = False) -> AgentFinish:
    message = ("I couldn't select a lookup. Please try again." if error else
               "Please specify the policy topic or the current record you want to check.")
    turn = current_turn.get()
    if turn:
        turn.outcome = ChatResponse(message=message, status="ERROR" if error else "NEEDS_INPUT")
    return AgentFinish(return_values={"output": message}, log="")


def create_read_router(model, allowed: set[str]):
    """Bind a trusted menu once. Keep every question and decision local to its turn."""
    choices = {name: description for name, description in _READS.items() if name in allowed}
    if "search_loan_policies" in choices:
        choices[_ELIGIBILITY] = "Check handoff rules and live facts for explicitly named participants."
    choices["clarify"] = "Ask the user to specify a supported read-only question."
    schemas = [_function(name, description) for name, description in choices.items()]
    tool_tokens = budget.count(serialize(schemas))
    instructions = SystemMessage(content=load_router_prompt("v1").format(choices=", ".join(choices)))

    def select(text: str, *, followup_target: str | None = None) -> AgentAction | AgentFinish:
        if followup_target is not None:
            remaining()
            turn = current_turn.get()
            name = turn.previous_read_tool if turn else None
            if (not turn or name not in USER_LOOKUPS or name not in choices
                    or not followup_target or followup_target.lower() in INDIRECT_REFERENCES):
                return _stop()
            turn.followup_username = followup_target.lower()
            return AgentAction(tool=name, tool_input={"input_str": text}, log="")

        messages = [instructions, HumanMessage(content=text)]
        budget.remaining_tokens(messages, tool_tokens)
        remaining()
        try:
            reply = model.invoke(messages, tools=schemas, parallel_tool_calls=False)
        except (TimeoutError, ModelAuthenticationError):
            raise
        except Exception:
            return _stop(error=True)
        remaining()
        if (reply.invalid_tool_calls or len(reply.tool_calls) != 1
                or reply.additional_kwargs.get("refusal")
                or reply.response_metadata.get("finish_reason") not in (None, "stop", "tool_calls")):
            return _stop()
        call = reply.tool_calls[0]
        name, args = call["name"], call["args"]
        if name not in choices or name == "clarify":
            return _stop()
        if name == _ELIGIBILITY:
            # The policy tool verifies literal participants against the original turn.
            if (set(args) not in ({"source"}, {"source", "destination"})
                    or not all(isinstance(v, str) and v for v in args.values())):
                return _stop()
            return AgentAction(tool="search_loan_policies", tool_input={"input_str": text, **args}, log="")
        if args:
            return _stop()
        if name in USER_LOOKUPS:
            # Supply a verified pronoun reference only to the username extractor.
            # The router itself never receives history or Spring observations.
            turn = current_turn.get()
            username = turn.business.username if turn else None
            if username and not turn.mentions(username) and turn.can_target(username):
                text = f"{text}\nLast verified username: {username}."
        return AgentAction(tool=name, tool_input={"input_str": text}, log="")

    return select
