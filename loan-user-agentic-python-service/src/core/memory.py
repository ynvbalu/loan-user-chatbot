"""Bounded conversation state for the single-process local chatbot."""
import asyncio
import re
from threading import Lock
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic
from typing import TYPE_CHECKING
from uuid import UUID

from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, HumanMessage

from src.core.models import AvailabilityData, ChatResponse, LoanCountData, RetrievalDetails
from src.rag.strategy import SearchStrategy
from src.review.application_fields import ExtractionResult
from src.review.clarification import ClarificationState
from src.review.decisions import DecisionReceipt
from src.review.exception_models import ExceptionResult
from src.review.flags import FlagReport
from src.review.holds import HoldRegister
from src.review.policy_models import PolicyResult
from src.review.models import ApplicationResult, ReviewResult

if TYPE_CHECKING:
    from src.review.human import ReviewPause

MAX_EXCHANGES = 10
MAX_SESSIONS = 256
IDLE_SECONDS = 3600
CONFIRM_SECONDS = 300
MAX_REPLIES = 128
USER_LOOKUPS = frozenset({"check_user_ooo", "check_user_loans"})
INDIRECT_REFERENCES = frozenset((
    "i me my mine myself we us our ours ourselves you your yours yourself yourselves "
    "he him his himself she her hers herself they them their theirs themselves it its itself "
    "someone somebody anyone anybody everyone everybody nobody who whom whoever either neither "
    "this that these those"
).split())


@dataclass(frozen=True)
class Transfer:
    source: str
    destination: str
    created: float = field(default_factory=monotonic)
    operation_id: UUID | None = None


@dataclass(frozen=True)
class BusinessContext:
    """A validated reference only. Status and ownership always come from Spring."""
    username: str | None = None


@dataclass
class Turn:
    # Keep the original words separate from the model's rewritten tool input.
    text: str
    business: BusinessContext = field(default_factory=BusinessContext)
    previous_question: str = ""
    proposal: Transfer | None = None
    resolved: set[str] = field(default_factory=set)
    ambiguous: bool = False
    operation_id: UUID | None = None
    write_lock: Lock = field(default_factory=Lock, repr=False)
    write_request: tuple[str, str] | None = None
    write_answer: str | None = None
    outcome: ChatResponse | None = None
    previous_read_tool: str | None = None
    followup_username: str | None = None
    search_strategy: SearchStrategy = SearchStrategy.SEMANTIC
    needs_workload_role: bool = False

    def mentions(self, username: str, *, previous: bool = False) -> bool:
        text = self.previous_question if previous else self.text
        return bool(re.search(rf"(?<![\w.-]){re.escape(username)}(?![\w-]|\.\w)", text, re.I))

    def can_read(self, username: str) -> bool:
        if self.followup_username is not None:
            # A named follow-up must not silently recheck the previous person.
            return username == self.followup_username and self.mentions(username)
        if self.mentions(username) or self.business.username == username:
            return True
        # A preceding question may help a read-only follow-up, never a write.
        return (
            self.business.username is None
            and bool(re.search(r"\b(he|she|his|her|their|they)\b", self.text, re.I))
            and self.mentions(username, previous=True)
        )

    def can_target(self, username: str) -> bool:
        if self.mentions(username):
            return True
        return (
            not self.ambiguous
            and self.business.username == username
            and not self.resolved.difference({username})
            and bool(re.search(r"\b(he|she|him|her|his|their|them|they)\b", self.text, re.I))
        )

    def observe(self, username: str) -> None:
        # Do not promote arbitrary text or a model-invented name into future prompts.
        if (re.fullmatch(r"[\w.-]{1,64}", username)
                and (self.mentions(username) or self.business.username == username)):
            self.resolved.add(username)
        else:
            self.ambiguous = True

    def successful_user_lookup(self) -> str | None:
        result = self.outcome
        if (result and result.status == "SUCCESS" and result.tool_used in USER_LOOKUPS
                and isinstance(result.data, (AvailabilityData, LoanCountData))
                and not self.ambiguous and not self.proposal and not self.write_request
                and self.resolved == {result.data.username}):
            return result.tool_used
        return None

    def next_business(self) -> BusinessContext:
        if self.ambiguous or self.proposal or len(self.resolved) > 1:
            return BusinessContext()
        return BusinessContext(next(iter(self.resolved))) if self.resolved else self.business


current_turn: ContextVar[Turn | None] = ContextVar("current_turn", default=None)


@dataclass(frozen=True)
class Reply:
    fingerprint: bytes
    answer: str
    structured: ChatResponse | None = None
    replayed: bool = False
    created: float = field(default_factory=monotonic)
    retrieval: RetrievalDetails | None = None


@dataclass
class ReviewReceipt:
    scenario: str
    created: float = field(default_factory=monotonic)
    result: ApplicationResult | ExtractionResult | ReviewResult | Reply | None = None
    clarifications: ClarificationState | None = field(default=None, repr=False)
    policy_revision: int | None = None
    policy_result: PolicyResult | None = field(default=None, repr=False)
    exception_started: bool = False
    exception_result: ExceptionResult | None = field(default=None, repr=False)
    hold_register: HoldRegister | None = field(default=None, repr=False)
    hold_digest: str | None = field(default=None, repr=False)
    flag_reports: tuple[FlagReport, ...] = field(default=(), repr=False)
    flag_digest: str | None = field(default=None, repr=False)
    reviewer_decisions: dict[str, DecisionReceipt] = field(default_factory=dict, repr=False)
    review_pause: "ReviewPause | None" = field(default=None, repr=False)

    @property
    def current_decision(self) -> DecisionReceipt | None:
        last = next(reversed(self.reviewer_decisions.values()), None)
        if (last and last.choice.revision == self.policy_revision
                and last.choice.hold_version == (self.hold_register.version if self.hold_register else 0)
                and last.choice.flag_version == len(self.flag_reports)):
            return last
        return None


@dataclass
class Conversation:
    history: InMemoryChatMessageHistory = field(default_factory=InMemoryChatMessageHistory)
    business: BusinessContext = field(default_factory=BusinessContext)
    last_read_tool: str | None = None
    needs_workload_role: bool = False
    pending: Transfer | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_used: float = field(default_factory=monotonic)
    participants: int = 0
    replies: dict[UUID, Reply] = field(default_factory=dict)
    # A burst of scripted reviews must never evict a business write receipt.
    reviews: dict[UUID, ReviewReceipt] = field(default_factory=dict)

    def take_turn(self) -> tuple[Transfer | None, str | None, bool]:
        """Consume the one-turn state only after validating and checking replay."""
        previous = self.pending, self.last_read_tool, self.needs_workload_role
        self.pending = self.last_read_tool = None
        self.needs_workload_role = False
        return previous

    def review_receipt(self, request_id: UUID) -> ReviewReceipt | None:
        receipt = self.reviews.get(request_id)
        if receipt and monotonic() - receipt.created >= IDLE_SECONDS:
            del self.reviews[request_id]
            return None
        return receipt

    def reserve_review(self, request_id: UUID, scenario: str) -> ReviewReceipt:
        if len(self.reviews) >= MAX_REPLIES:
            del self.reviews[next(iter(self.reviews))]
        receipt = ReviewReceipt(scenario)
        self.reviews[request_id] = receipt
        return receipt

    def replay(self, request_id: UUID) -> Reply | None:
        reply = self.replies.get(request_id)
        if reply and monotonic() - reply.created >= IDLE_SECONDS:
            del self.replies[request_id]
            return None
        return reply

    def record(self, request_id: UUID, reply: Reply) -> None:
        if len(self.replies) >= MAX_REPLIES:
            del self.replies[next(iter(self.replies))]
        self.replies[request_id] = reply

    @property
    def busy(self) -> bool:
        return self.participants > 0 or self.lock.locked()

    @asynccontextmanager
    async def serialized(self):
        # Pin the same conversation across lock handoffs, including queued resets.
        self.participants += 1
        try:
            async with self.lock:
                yield
        finally:
            self.participants -= 1
            self.last_used = monotonic()

    def remember(self, question: str, answer: str) -> None:
        self.history.add_messages([HumanMessage(content=question), AIMessage(content=answer)])
        del self.history.messages[:-2 * MAX_EXCHANGES]
        self.last_used = monotonic()


_sessions: dict[UUID | tuple[str, UUID], Conversation] = {}


def conversation(session_id: UUID | None, request_id: UUID | None = None) -> Conversation:
    """Called on the event loop. Requests without a session remain independent."""
    # Keep sessionless submissions in a separate namespace.
    slot: UUID | tuple[str, UUID]
    if session_id is not None:
        slot = session_id
    elif request_id is not None:
        slot = ("submission", request_id)
    else:
        return Conversation()
    now = monotonic()
    for key, chat in list(_sessions.items()):
        if not chat.busy and now - chat.last_used >= IDLE_SECONDS:
            del _sessions[key]
    if slot not in _sessions:
        if len(_sessions) >= MAX_SESSIONS:
            idle = [key for key, chat in _sessions.items() if not chat.busy]
            if not idle:
                raise RuntimeError("All conversation slots are in use")
            del _sessions[min(idle, key=lambda key: _sessions[key].last_used)]
        _sessions[slot] = Conversation()
    return _sessions[slot]


@asynccontextmanager
async def retained_session(session_id: UUID):
    """Serialize edits with reset and chat, without creating a missing session."""
    chat = _sessions.get(session_id)
    if chat is None:
        yield None
        return
    async with chat.serialized():
        yield chat


async def retained_review(session_id: UUID, request_id: UUID) -> ReviewReceipt | None:
    """Wait for an in-flight check without creating a session or taking a turn."""
    async with retained_session(session_id) as chat:
        return chat.review_receipt(request_id) if chat else None


async def clear_conversation(session_id: UUID) -> None:
    chat = _sessions.get(session_id)
    if chat is not None:
        async with chat.serialized():
            chat.history.clear()
            chat.replies.clear()
            chat.reviews.clear()
            chat.business = BusinessContext()
            chat.take_turn()
            if chat.participants == 1 and _sessions.get(session_id) is chat:
                del _sessions[session_id]
