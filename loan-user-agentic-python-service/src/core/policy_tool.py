"""Read-only, terminal policy lookup for explicitly enabled training chats."""

import logging
import re
from urllib.parse import quote

from langchain_core.tools import BaseTool

from src.config import settings
from src.config.settings import BASE_API_URL
from src.core import backend_client as backend
from src.core.memory import current_turn
from src.core.models import PolicyCitation, PolicyData
from src.core.skills import Skill, select_skills
from src.core.token_usage import measure_tool
from src.core.tools import _loan_count, _result

logger = logging.getLogger(__name__)

# Names must come from an explicit, narrow question in this turn. Neither
# generated text nor a previous transfer can supply participants.
_NAME = r"[\w-][\w.-]{0,63}"
_HANDOFF = re.compile(
    rf"(?:can|could|may) (?:({_NAME})'s loans (?:go|move|be transferred) to"
    rf"|(?:i )?(?:transfer|move|reassign) (?:all )?loans from ({_NAME}) to) "
    rf"({_NAME})(?: under (?:the )?(?:chat )?(?:rules|policy))?[?.!]?",
    re.I,
)
_RETURN = re.compile(rf"is (?:the )?transfer (?:still )?allowed after ({_NAME}) returns[?.!]?", re.I)
_DOCUMENT = re.compile(r"\b(?:LOAN-(?:POL|API)|OOO|CHAT|OPS|AUTH|RISK|SLA|LOAD|ESC|DOC|CTRL)-\d{3}\b", re.I)


def _participants(text: str) -> tuple[str | None, str | None]:
    question = " ".join(text.casefold().replace("’", "'").split())
    match = _HANDOFF.fullmatch(question)
    if match:
        return match[1] or match[2], match[3]
    returned = _RETURN.fullmatch(question)
    return (returned[1], None) if returned else (None, None)


def fixed_policy_request(text: str) -> bool:
    """Preserve explicit document references and existing named advisory checks."""
    return bool(_DOCUMENT.search(text) or _participants(text)[0])


def is_policy_request(text: str, policy: tuple[Skill, ...]) -> bool:
    return bool(select_skills(policy, text) or fixed_policy_request(text))


def _current_facts(source: str, destination: str | None) -> str:
    """Only GETs against Spring. Do not transmit these observations to the model."""
    owner = quote(source, safe="")
    try:
        user = backend.read(f"{BASE_API_URL}/api/users/username/{owner}")
        if user.status_code == 404:
            return f"Source {source} was not found. Chat transfer is blocked."
        away = user.json()["oooStatus"]
        if type(away) is not bool:
            raise ValueError("Invalid status")
        if not away:
            return f"{source} is in office. Chat transfer is blocked."
        if not destination:
            return f"{source} is out of office. Destination and ownership have not been verified."
        if source == destination:
            return "The source and destination are the same. Chat transfer is blocked."
        loans = backend.read(f"{BASE_API_URL}/api/loans/username/{owner}/has-loans")
        count = _loan_count(loans.json())
        target = quote(destination, safe="")
        exists = backend.read(f"{BASE_API_URL}/api/users/exists/username/{target}").json()
        if type(exists) is not bool:
            raise ValueError("Invalid destination")
        presence = "exists" if exists else "does not exist"
        verdict = "The basic chat checks appear satisfied." if count and exists else "Chat transfer is blocked."
        return f"{source} is out of office and has {count} loan(s). {destination} {presence}. {verdict}"
    except TimeoutError:
        raise
    except Exception:
        return "Could not verify current availability, ownership and destination. Check the dashboard."


def _format_answer(report: dict) -> tuple[str, PolicyData]:
    # Only copy public citation fields from the local resolver. Omit file paths,
    # retrieval internals and full passages.
    data = PolicyData(as_of=report["as_of"], citations=[
        PolicyCitation(**{key: entry[key] for key in PolicyCitation.model_fields})
        for entry in report["citations"]
    ])
    lines = [f"Training policy as of {data.as_of}", report["answer"]]
    for ref in data.citations:
        page = f", page {ref.page}" if ref.page else ""
        lines.append(f"[{ref.reference}] {ref.document_id} v{ref.version}, section {ref.section}, {ref.heading}{page}")
    return "\n".join(lines), data


class SearchLoanPolicies(BaseTool):
    name: str = "search_loan_policies"
    description: str = "Read verified training policies and cite the applicable passages. Never change records."
    return_direct: bool = True

    @measure_tool()
    def _run(self, input_str: str, copied: bool = False, source: str | None = None,
             destination: str | None = None) -> str:
        turn = current_turn.get()
        if not settings.RAG_ENABLED or not turn or turn.text != input_str:
            return _result(self.name, "REJECTED", "Please ask a policy question directly.")
        if re.fullmatch(r"(?:which|what) (?:rules|policies) apply(?: now)?[?.!]?", input_str, re.I):
            return _result(self.name, "NEEDS_INPUT", "Which policy topic or document do you mean?")
        if source is not None or destination is not None:
            # The selector cannot supply names from history or its own examples.
            names = [source] if destination is None else [source, destination]
            if (not settings.RAG_DYNAMIC_ROUTING or copied or not source
                    or any(not re.fullmatch(_NAME, name) or not turn.mentions(name)
                           or name.casefold() in {"he", "she", "they", "him", "her", "them", "his", "their"}
                           for name in names)):
                return _result(self.name, "NEEDS_INPUT", "Please name the transfer participants explicitly.")
            source = source.lower()
            destination = destination.lower() if destination else None
        else:
            source, destination = _participants(input_str)
        question = "What does LOAN-POL-001 require for a chat transfer?" if source else input_str
        backend.remaining()
        data = None
        try:
            if copied:
                from src.rag.phrases import lookup
                report = lookup(input_str)
            else:
                from src.rag import retriever
                report = retriever.run(question, live=True, prompt_version=settings.RAG_ANSWER_VERSION,
                                       rewrite_query=settings.RAG_QUERY_REWRITE and source is None)
            if report["status"] == "answered":
                message, data = _format_answer(report)
                status = "SUCCESS"
            elif report.get("reason") == "ambiguous_question":
                message = "Could you specify which policy or situation you mean?"
                status = "NEEDS_INPUT"
            else:
                message = "I couldn't verify a complete answer from the available training policies."
                status = "NEEDS_INPUT"
        except TimeoutError:
            raise
        except Exception as exc:
            logger.warning("Policy search unavailable (%s)", type(exc).__name__)
            status = "ERROR"
            message = "Policy search is unavailable. Please try again later."
        backend.remaining()
        if source:
            message += "\n\nCurrent records\n" + _current_facts(source, destination)
        else:
            message += "\n\nCurrent records were not checked."
        return _result(self.name, status, message + " No changes were made.", data)


search_loan_policies = SearchLoanPolicies()
