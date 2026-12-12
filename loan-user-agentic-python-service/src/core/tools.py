import json
import logging
import re
from urllib.parse import quote

import requests
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.config.provider import Provider
from src.config.settings import (
    BASE_API_URL, LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LOAN_TRANSFER_API_URL,
    OUTPUT_TOKEN_RESERVE, PROMPT_VERSION,
)
from src.core.context import ContextLimitExceeded, budget
from src.core.llm_factory import create_llm
from src.core.memory import Transfer, current_turn
from src.core.prompt_loader import load_prompts

logger = logging.getLogger(__name__)
prompts = load_prompts(PROMPT_VERSION)

llm = create_llm(LLM_PROVIDER, LLM_MODEL, LLM_API_KEY, OUTPUT_TOKEN_RESERVE)
logger.info("Using %s for agent and extraction calls", LLM_PROVIDER.value)


def _extract(name: str, input_str: str):
    prompt = prompts[name].format(input_str=input_str)
    budget.remaining_tokens([HumanMessage(content=prompt)])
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


def requested_status(text: str, username: str) -> bool | None:
    """Only one explicit, positive command can authorize a status change."""
    command = re.fullmatch(
        r"(?:(?:can|could|would) you )?(?:please )?(?:mark|set|make|change|update) "
        r"(?P<target>[\w.-]+)(?:'s)? (?:(?:ooo )?status |availability )?(?:as |to )?"
        r"(?P<state>(?:not )?(?:ooo|available|out of (?:the )?office)|unavailable|in (?:the )?office|true|false)"
        r"[.!?]?",
        " ".join(text.lower().replace("\u2019", "'").split()),
    )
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


def all_loans_request(text: str, source: str, destination: str) -> bool:
    """Validate the original scope before offering a single-use approval."""
    owner = re.escape(source)
    target = re.escape(destination)
    return bool(re.fullmatch(
        r"(?:(?:can|could|would) you )?(?:please )?(?:transfer|move|reassign|give|assign|send) "
        rf"(?:(?:all )?(?:the )?loans from (?:{owner}|him|her|them)"
        rf"|(?:all (?:of )?)?(?:{owner}'s|his|her|their) loans"
        r"|them|all of them)"
        rf" to (?:{target}|him|her|them)[.!?]?",
        " ".join(text.lower().replace("\u2019", "'").split()),
    ))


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

    def _run(self, input_str: str) -> str:
        try:
            extraction_result = _extract("transfer", input_str)
            
            try:
                names = TransferNames.model_validate_json(extraction_result.content)
            except (ValidationError, TypeError):
                return "Please specify only the source and destination for an all-loan transfer."

            from_username = names.fromUsername.lower()
            to_username = names.toUsername.lower()
            if from_username == to_username:
                return "Please specify two different usernames."

            turn = current_turn.get()
            original = turn.text if turn else input_str
            if turn:
                targets_known = turn.can_target(from_username) and turn.can_target(to_username)
                # A transfer concerns two people, so neither becomes the implicit next target.
                turn.ambiguous = True
                if not targets_known:
                    return "Please specify both the source and destination usernames."
            if not all_loans_request(original, from_username, to_username):
                return ("Chat supports only all loans. Specify transfer all loans from SOURCE to "
                        "DESTINATION or use the manual API for selected loan IDs.")
            # Only a fully specified command can proceed without a second turn.
            explicit = re.fullmatch(
                rf"(?:please\s+)?(?:transfer|move|reassign)\s+(?:all\s+)?(?:the\s+)?loans\s+"
                rf"from\s+{re.escape(from_username)}\s+to\s+{re.escape(to_username)}[.!]?",
                original.strip(), re.IGNORECASE,
            )
            if not explicit:
                if turn is None:
                    return "Please specify both usernames: transfer all loans from SOURCE to DESTINATION."
                turn.proposal = Transfer(from_username, to_username)
                return (f"Transfer all loans from {from_username} to {to_username}? "
                        "Reply Yes to confirm or No to cancel.")
            return execute_transfer(from_username, to_username)
        except ContextLimitExceeded:
            raise
        except Exception:
            logger.error("Transfer request could not be interpreted")
            return "Could not understand the transfer. Please specify both usernames."


def execute_transfer(from_username: str, to_username: str) -> str:
    """Check current data at execution time, including after a confirmation."""
    try:
        # Use the exact source from the transfer, without asking the model to parse it again.
        source = quote(from_username, safe="")
        status = requests.get(f"{BASE_API_URL}/api/users/username/{source}/ooo", timeout=10)
        status.raise_for_status()
        if status.json() is not True:
            return f"Cannot transfer loans: {from_username} is not confirmed to be out of office."

        loans = requests.get(f"{BASE_API_URL}/api/loans/username/{source}/has-loans", timeout=10)
        loans.raise_for_status()
        if loans.json().get("hasLoans") is not True:
            return f"Cannot transfer loans: User '{from_username}' has no loans to transfer."

        response = requests.post(
            LOAN_TRANSFER_API_URL,
            json={
                "fromUsername": from_username,
                "toUsername": to_username,
                "requireSourceOoo": True,
            },
            timeout=10,
        )
        if response.status_code in (404, 409):
            return f"Cannot transfer loans: {response.json()['message']}"
        response.raise_for_status()
        return f"Successfully transferred loans from {from_username} to {to_username}"

    except Exception:
        logger.error("Transfer failed")
        return "Failed to transfer loans. Check both users' assignments before retrying."


class GetUserCountTool(BaseTool):
    name: str = "get_user_count"
    description: str = """Get the total number of users in the system.
    This tool can be used when someone asks about:
    - How many users are there?
    - What's the total number of users?
    - Get me the user count
    - Count of users
    The tool will return the total number of users in the system."""

    def _run(self, input_str: str = "") -> str:
        try:
            logger.debug("Getting user count...")
            response = requests.get(
                f"{BASE_API_URL}/api/users/count",
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            
            try:
                result = response.json()
                if isinstance(result, int):
                    count = result
                else:
                    count = result.get('count', 0)
                
                return f"There are {count} users in the system."
            except json.JSONDecodeError:
                try:
                    count = int(response.text)
                    return f"There are {count} users in the system."
                except ValueError:
                    return f"Successfully retrieved user count: {response.text}"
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

    def _run(self, input_str: str) -> str:
        try:
            username = _read_username("check_ooo", input_str)
            if not username:
                return "Which username do you mean?"
            turn = current_turn.get()
            response = requests.get(
                f"{BASE_API_URL}/api/users/username/{quote(username, safe='')}",
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 404:
                if turn:
                    turn.ambiguous = True
                return f"User '{username}' does not exist in the system."
            
            response.raise_for_status()
            
            try:
                result = response.json()
                is_ooo = result.get("oooStatus", False)
                if turn and isinstance(result.get("oooStatus"), bool):
                    turn.observe(username)
            except json.JSONDecodeError:
                raise ValueError("Failed to parse user data")
            
            if "available" in input_str.lower():
                return f"User {username} is {'not available (OOO)' if is_ooo else 'available'}"
            else:
                return f"User {username} is {'Out of Office' if is_ooo else 'in office'}"
                
        except ContextLimitExceeded:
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

    def _run(self, input_str: str) -> str:
        try:
            username = _read_username("check_loans", input_str)
            if not username:
                return "Which username do you mean?"
            turn = current_turn.get()
            encoded = quote(username, safe="")
            response = requests.get(
                f"{BASE_API_URL}/api/loans/username/{encoded}/has-loans",
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 404:
                if turn:
                    turn.ambiguous = True
                return f"User '{username}' does not exist in the system."
            
            response.raise_for_status()
            result = response.json()
            
            has_loans = result.get("hasLoans", False)
            loan_count = result.get("loanCount", 0)
            if turn:
                # An empty loan query alone does not establish that the user exists.
                if has_loans is not True:
                    exists = requests.get(f"{BASE_API_URL}/api/users/exists/username/{encoded}", timeout=10)
                    exists.raise_for_status()
                    if exists.json() is not True:
                        turn.ambiguous = True
                        return f"User '{username}' does not exist in the system."
                turn.observe(username)
            
            if has_loans:
                return f"User {username} has {loan_count} loan(s)"
            else:
                return f"User {username} has no loans"
                
        except ContextLimitExceeded:
            raise
        except Exception as e:
            logger.error("check_user_loans failed (%s)", type(e).__name__)
            raise ValueError("Failed to check loans") from e

class SetUserOOOTool(BaseTool):
    name: str = "set_user_ooo"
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

    def _run(self, input_str: str) -> str:
        try:
            extraction_result = _extract("set_ooo", input_str)
            
            try:
                change = StatusChange.model_validate_json(extraction_result.content)
            except (ValidationError, TypeError):
                return "Please specify a username and whether they should be out of office or available."

            username = change.username.lower()
            ooo_status = change.oooStatus
            turn = current_turn.get()
            if turn and not turn.can_target(username):
                turn.ambiguous = True
                return "Which username should I update?"
            if requested_status(turn.text if turn else input_str, username) is not ooo_status:
                return "Please explicitly request one change, such as Mark Alex as available."
            response = requests.put(
                f"{BASE_API_URL}/api/users/username/{quote(username, safe='')}/ooo",
                json={"oooStatus": ooo_status},
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 404:
                if turn:
                    turn.ambiguous = True
                return f"User '{username}' does not exist in the system."
            
            response.raise_for_status()
            
            try:
                result = response.json()
                actual_status = result.get("oooStatus", ooo_status)
                if turn:
                    turn.observe(username)
                status_word = "Out of Office" if actual_status else "available"
                return f"Successfully set user {username} as {status_word}"
            except json.JSONDecodeError:
                status_word = "Out of Office" if ooo_status else "available"
                return f"Successfully set user {username} as {status_word}"
                
        except ContextLimitExceeded:
            raise
        except Exception as e:
            logger.error("set_user_ooo failed (%s)", type(e).__name__)
            raise ValueError("Failed to set OOO status") from e

# Initialize tools
logger.debug("Initializing tools...")
transfer_loan = TransferLoanTool()
get_user_count = GetUserCountTool()
check_user_ooo = CheckUserOOOTool()
check_user_loans = CheckUserLoansTool()
set_user_ooo = SetUserOOOTool()
logger.debug("All tools initialized successfully")
