import logging
import re
from urllib.parse import quote

from langchain_core.exceptions import ModelAuthenticationError
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.config.provider import Provider
from src.config.settings import (
    BASE_API_URL, LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LOAN_TRANSFER_API_URL,
    MODEL_TIMEOUT_SECONDS, OUTPUT_TOKEN_RESERVE, PROMPT_VERSION,
)
from src.core import backend_client as backend
from src.core.context import ContextLimitExceeded, budget
from src.core.llm_factory import create_llm
from src.core.memory import Transfer, current_turn
from src.core.models import (
    AvailabilityData, ChatData, ChatResponse, ChatStatus, LoanCountData, ToolName, TransferData,
    UserCountData,
)
from src.core.prompt_loader import load_prompts
from src.core.token_usage import measure_tool

logger = logging.getLogger(__name__)
prompts = load_prompts(PROMPT_VERSION)

llm = create_llm(LLM_PROVIDER, LLM_MODEL, LLM_API_KEY, OUTPUT_TOKEN_RESERVE,
                 timeout=MODEL_TIMEOUT_SECONDS)
logger.info("Using %s for agent and extraction calls", LLM_PROVIDER.value)


def _extract(name: str, input_str: str):
    prompt = prompts[name].format(input_str=input_str)
    budget.remaining_tokens([HumanMessage(content=prompt)])
    backend.remaining()
    if LLM_PROVIDER is Provider.MISTRAL:
        return llm.invoke(prompt, response_format={"type": "json_object"})
    return llm.invoke(prompt)


class UserName(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    username: str = Field(pattern=r"^[\w.-]{1,64}$")


class StatusChange(UserName):
    oooStatus: bool


def _read_username(template: str, input_str: str) -> str | None:
    result = _extract(template, input_str)
    try:
        username = UserName.model_validate_json(result.content).username.lower()
    except (ValidationError, TypeError):
        return None
    turn = current_turn.get()
    if turn and not turn.can_read(username):
        turn.ambiguous = True
        return None
    return username


def _command_text(text: str) -> str:
    """Normalize formatting for validation only. Keep the original for direct execution."""
    text = text.rstrip().removesuffix("\\")
    return " ".join(text.lower().replace("\u2019", "'").split())


_REQUEST_PREFIX = r"(?:then,? )?(?:(?:can|could|would) you )?(?:please )?"


def _status_command(text: str) -> re.Match | None:
    return re.fullmatch(
        rf"{_REQUEST_PREFIX}(?:mark|set|make|change|update) "
        r"(?P<target>[\w.-]+)(?:'s)? (?:(?:ooo )?status |availability )?(?:as |to )?"
        r"(?P<state>(?:not )?(?:ooo|available|out of (?:the )?office)|unavailable|in (?:the )?office|true|false)"
        r"[.!?]?",
        _command_text(text),
    )


def requested_status(text: str, username: str) -> bool | None:
    """Only one explicit, positive command can authorize a status change."""
    command = _status_command(text)
    if not command:
        return None
    target = command["target"]
    if target != username and target not in {"him", "her", "them"}:
        return None
    state = command["state"]
    if state in {"true", "false"} and "ooo" not in text.lower():
        return None
    return state in {"ooo", "out of office", "out of the office", "unavailable", "not available", "true"}


class TransferNames(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    fromUsername: str = Field(pattern=r"^[\w.-]{1,64}$")
    toUsername: str = Field(pattern=r"^[\w.-]{1,64}$")


def _transfer_command(text: str, owner: str, target: str) -> bool:
    return bool(re.fullmatch(
        rf"(?:(?:since |because )?{owner} is (?:ooo|out of (?:the )?office|unavailable)(?: today)?[,.] )?"
        rf"{_REQUEST_PREFIX}(?:transfer|move|reassign|give|assign|send) "
        rf"(?:(?:all )?(?:the )?loans from (?:{owner}|him|her|them)"
        rf"|(?:all (?:of )?)?(?:{owner}'s|his|her|their) loans"
        r"|them|all of them)"
        rf" to (?:{target}|him|her|them)[.!?]?",
        _command_text(text),
    ))


def all_loans_request(text: str, source: str, destination: str) -> bool:
    """Validate the original scope before offering a single-use approval."""
    return _transfer_command(text, re.escape(source), re.escape(destination))


def is_change_command(text: str) -> bool:
    """Keep possible actions in the original workflow. Only the tools authorize them."""
    name = r"[\w.-]{1,64}"
    return bool(_status_command(text)) or _transfer_command(text, name, name)


def _loan_count(data: dict) -> int:
    count = data.get("loanCount")
    if type(count) is not int or count < 0 or data.get("hasLoans") is not (count > 0):
        raise ValueError("Inconsistent loan information")
    return count


def _result(tool: ToolName, status: ChatStatus, message: str, data: ChatData | None = None) -> str:
    """Preserve LangChain's text observation and capture the last typed tool result."""
    turn = current_turn.get()
    if turn:
        turn.outcome = ChatResponse(message=message, status=status, tool_used=tool, data=data)
    return message


def _write_once(name, text, action):
    turn = current_turn.get()
    if turn is None:
        return action(text)
    # LangChain may dispatch tools on worker threads. Serialize the first action
    # and retain even an uncertain answer, so a second invocation cannot retry it.
    with turn.write_lock:
        if turn.write_request is not None:
            if turn.write_request == (name, text) and turn.write_answer:
                return turn.write_answer
            return _result(name, "REJECTED", "Only one change is allowed per message. Check current records.")
        turn.write_request = (name, text)
        turn.write_answer = action(text)
        return turn.write_answer


class TransferLoanTool(BaseTool):
    name: str = "transfer_loan"
    return_direct: bool = True
    description: str = """Transfer loans between users. The input can be in natural language.
    Examples:
    - "Transfer loans from user1 to user2"
    - "Move user1's loans to user2"
    - "Give user1's loans to user2"
    This tool only supports all loans. For specific loan IDs, direct the user to the API.
    The tool will understand the request and make the transfer.
    IMPORTANT: The transfer will only proceed if the source user (user1) is confirmed to be OOO."""

    @measure_tool()
    def _run(self, input_str: str) -> str:
        return _write_once(self.name, input_str, self._apply)

    def _apply(self, input_str: str) -> str:
        try:
            extraction_result = _extract("transfer", input_str)
            
            try:
                names = TransferNames.model_validate_json(extraction_result.content)
            except (ValidationError, TypeError):
                return _result(
                    self.name, "NEEDS_INPUT",
                    "Please specify only the source and destination for an all-loan transfer.",
                )

            from_username = names.fromUsername.lower()
            to_username = names.toUsername.lower()
            if from_username == to_username:
                return _result(self.name, "NEEDS_INPUT", "Please specify two different usernames.")

            turn = current_turn.get()
            original = turn.text if turn else input_str
            if turn:
                targets_known = turn.can_target(from_username) and turn.can_target(to_username)
                # A transfer concerns two people, so neither becomes the implicit next target.
                turn.ambiguous = True
                if not targets_known:
                    return _result(
                        self.name, "NEEDS_INPUT",
                        "Please specify both the source and destination usernames.",
                    )
            if not all_loans_request(original, from_username, to_username):
                return _result(
                    self.name, "NEEDS_INPUT",
                    "Chat supports only all loans. Specify transfer all loans from SOURCE to "
                    "DESTINATION or use the manual API for selected loan IDs.",
                )
            # Only a fully specified command can proceed without a second turn.
            explicit = re.fullmatch(
                rf"(?:please\s+)?(?:transfer|move|reassign)\s+(?:all\s+)?(?:the\s+)?loans\s+"
                rf"from\s+{re.escape(from_username)}\s+to\s+{re.escape(to_username)}[.!]?",
                original.strip(), re.IGNORECASE,
            )
            if not explicit:
                if turn is None:
                    return _result(
                        self.name, "NEEDS_INPUT",
                        "Please specify both usernames: transfer all loans from SOURCE to DESTINATION.",
                    )
                turn.proposal = Transfer(from_username, to_username, operation_id=turn.operation_id)
                return _result(
                    self.name, "PENDING_APPROVAL",
                    f"Transfer all loans from {from_username} to {to_username}? "
                    "Reply Yes to confirm or No to cancel.",
                    TransferData(from_username=from_username, to_username=to_username),
                )
            return execute_transfer(from_username, to_username)
        except (ContextLimitExceeded, ModelAuthenticationError):
            raise
        except Exception:
            logger.error("Transfer request could not be interpreted")
            return _result(
                self.name, "NEEDS_INPUT",
                "Could not understand the transfer. Please specify both usernames.",
            )


def execute_transfer(from_username: str, to_username: str) -> str:
    """Check current data at execution time, including after a confirmation."""
    try:
        # Use the exact source from the transfer, without asking the model to parse it again.
        source = quote(from_username, safe="")
        status = backend.read(f"{BASE_API_URL}/api/users/username/{source}/ooo")
        if status.status_code == 404 or status.json() is not True:
            return _result(
                "transfer_loan", "REJECTED",
                f"Cannot transfer loans: {from_username} is not confirmed to be out of office.",
            )

        loans = backend.read(f"{BASE_API_URL}/api/loans/username/{source}/has-loans")
        if loans.status_code == 404 or not _loan_count(loans.json()):
            return _result(
                "transfer_loan", "REJECTED",
                f"Cannot transfer loans: User '{from_username}' has no loans to transfer.",
            )

    except Exception:
        logger.error("Transfer preflight failed")
        return _result(
            "transfer_loan", "ERROR",
            "Failed to transfer loans. Check both users' assignments before retrying.",
        )

    try:
        response = backend.write("POST", LOAN_TRANSFER_API_URL, {
            "fromUsername": from_username,
            "toUsername": to_username,
            "requireSourceOoo": True,
        })
        if response.status_code in (404, 409):
            return _result(
                "transfer_loan", "REJECTED",
                "Cannot transfer loans. Check both users, current assignments and availability.",
            )
        if response.status_code != 200:
            raise ValueError("Unconfirmed transfer")
        return _result(
            "transfer_loan", "SUCCESS",
            f"Successfully transferred loans from {from_username} to {to_username}",
            TransferData(from_username=from_username, to_username=to_username),
        )

    except Exception:
        logger.error("Transfer could not be confirmed")
        return _result(
            "transfer_loan", "UNCERTAIN",
            "The transfer may have completed. Check both users' assignments "
            "before retrying.",
        )


class GetUserCountTool(BaseTool):
    name: str = "get_user_count"
    description: str = """Get the total number of users in the system.
    This tool can be used when someone asks about:
    - How many users are there?
    - What's the total number of users?
    - Get me the user count
    - Count of users
    The tool will return the total number of users in the system."""

    @measure_tool()
    def _run(self, input_str: str = "") -> str:
        try:
            response = backend.read(f"{BASE_API_URL}/api/users/count")
            response.raise_for_status()
            data = response.json()
            count = data.get("count") if isinstance(data, dict) else data
            if type(count) is not int or count < 0:
                raise ValueError("Invalid user count")
            return _result(
                self.name, "SUCCESS",
                f"There are {count} users in the system.",
                UserCountData(user_count=count),
            )
        except Exception as e:
            logger.error("get_user_count failed (%s)", type(e).__name__)
            raise ValueError("Failed to get user count") from e

class CheckUserOOOTool(BaseTool):
    name: str = "check_user_ooo"
    description: str = """Check if a user is Out of Office (OOO).
    This tool can be used when someone asks about:
    - Is user1 OOO?
    - Check if user1 is out of office
    - Is user1 available?
    - Get OOO status for user1
    The tool will return whether the specified user is OOO or not."""

    @measure_tool()
    def _run(self, input_str: str) -> str:
        try:
            username = _read_username("check_ooo", input_str)
            if not username:
                return _result(self.name, "NEEDS_INPUT", "Which username do you mean?")
            turn = current_turn.get()
            response = backend.read(
                f"{BASE_API_URL}/api/users/username/{quote(username, safe='')}"
            )
            
            if response.status_code == 404:
                if turn:
                    turn.ambiguous = True
                return _result(self.name, "REJECTED", f"User '{username}' does not exist in the system.")
            
            is_ooo = response.json().get("oooStatus")
            if type(is_ooo) is not bool:
                raise ValueError("Invalid availability")
            if turn:
                turn.observe(username)

            if "available" in input_str.lower():
                label = "not available (OOO)" if is_ooo else "available"
            else:
                label = "Out of Office" if is_ooo else "in office"
            return _result(self.name, "SUCCESS", f"User {username} is {label}",
                           AvailabilityData(username=username, ooo_status=is_ooo))
        except (ContextLimitExceeded, ModelAuthenticationError):
            raise
        except Exception as e:
            logger.error("check_user_ooo failed (%s)", type(e).__name__)
            raise ValueError("Failed to check OOO status") from e

class CheckUserLoansTool(BaseTool):
    name: str = "check_user_loans"
    description: str = """Check if a user has any loans.
    This tool can be used when someone asks about:
    - Does user1 have any loans?
    - Check if user1 has loans
    - How many loans does user1 have?
    - Get loan count for user1
    The tool will return whether the specified user has loans and the total count."""

    @measure_tool()
    def _run(self, input_str: str) -> str:
        try:
            username = _read_username("check_loans", input_str)
            if not username:
                return _result(self.name, "NEEDS_INPUT", "Which username do you mean?")
            turn = current_turn.get()
            encoded = quote(username, safe="")
            response = backend.read(
                f"{BASE_API_URL}/api/loans/username/{encoded}/has-loans"
            )
            
            if response.status_code == 404:
                if turn:
                    turn.ambiguous = True
                return _result(self.name, "REJECTED", f"User '{username}' does not exist in the system.")
            
            loan_count = _loan_count(response.json())
            if turn:
                # An empty loan query alone does not establish that the user exists.
                if not loan_count:
                    exists = backend.read(f"{BASE_API_URL}/api/users/exists/username/{encoded}")
                    exists.raise_for_status()
                    found = exists.json()
                    if type(found) is not bool:
                        raise ValueError("Invalid identity response")
                    if not found:
                        turn.ambiguous = True
                        return _result(
                            self.name, "REJECTED",
                            f"User '{username}' does not exist in the system.",
                        )
                turn.observe(username)
            
            label = f"{loan_count} loan(s)" if loan_count else "no loans"
            return _result(self.name, "SUCCESS", f"User {username} has {label}",
                           LoanCountData(username=username, loan_count=loan_count))
        except (ContextLimitExceeded, ModelAuthenticationError):
            raise
        except Exception as e:
            logger.error("check_user_loans failed (%s)", type(e).__name__)
            raise ValueError("Failed to check loans") from e

class SetUserOOOTool(BaseTool):
    name: str = "set_user_ooo"
    return_direct: bool = True
    description: str = """Set a user's Out of Office (OOO) status.
    This tool can be used when someone wants to:
    - Set user1 as OOO
    - Mark user1 as out of office
    - Update user1's OOO status
    - Change user1's availability
    The tool will update the user's OOO status to either true or false.
    Examples:
    - "Set user1 as OOO"
    - "Mark user1 as not OOO"
    - "Update user1's OOO status to true"
    - "Change user1's availability to out of office"
    - "Set user1 as available"
    - "Mark user1 as in office"
    """

    @measure_tool()
    def _run(self, input_str: str) -> str:
        return _write_once(self.name, input_str, self._apply)

    def _apply(self, input_str: str) -> str:
        try:
            extraction_result = _extract("set_ooo", input_str)
            
            try:
                change = StatusChange.model_validate_json(extraction_result.content)
            except (ValidationError, TypeError):
                return _result(
                    self.name, "NEEDS_INPUT",
                    "Please specify a username and whether they should be out of office or available.",
                )

            username = change.username.lower()
            ooo_status = change.oooStatus
            turn = current_turn.get()
            if turn and not turn.can_target(username):
                turn.ambiguous = True
                return _result(self.name, "NEEDS_INPUT", "Which username should I update?")
            if requested_status(turn.text if turn else input_str, username) is not ooo_status:
                return _result(
                    self.name, "NEEDS_INPUT",
                    "Please explicitly request one change, such as Mark Alex as available.",
                )
            response = backend.write(
                "PUT", f"{BASE_API_URL}/api/users/username/{quote(username, safe='')}/ooo",
                {"oooStatus": ooo_status},
            )
            if response.status_code == 404:
                if turn:
                    turn.ambiguous = True
                return _result(self.name, "REJECTED", f"User '{username}' does not exist in the system.")
            
            if response.status_code != 200 or response.json().get("oooStatus") is not ooo_status:
                raise ValueError("Unconfirmed availability")
            if turn:
                turn.observe(username)
            status_word = "Out of Office" if ooo_status else "available"
            return _result(
                self.name, "SUCCESS",
                f"Successfully set user {username} as {status_word}",
                AvailabilityData(username=username, ooo_status=ooo_status),
            )
        except (ContextLimitExceeded, ModelAuthenticationError):
            raise
        except Exception:
            logger.error("Availability update could not be confirmed")
            return _result(
                self.name, "UNCERTAIN",
                "Could not confirm the update. It may have completed. "
                "Check the current availability before retrying.",
            )


# Initialize tools
transfer_loan = TransferLoanTool()
get_user_count = GetUserCountTool()
check_user_ooo = CheckUserOOOTool()
check_user_loans = CheckUserLoansTool()
set_user_ooo = SetUserOOOTool()
