"""Bounded conversation state for the single-process local chatbot."""
import asyncio
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic
from uuid import UUID

from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, HumanMessage

MAX_EXCHANGES = 10
MAX_SESSIONS = 256
IDLE_SECONDS = 3600
CONFIRM_SECONDS = 300


@dataclass(frozen=True)
class Transfer:
    source: str
    destination: str
    created: float = field(default_factory=monotonic)


@dataclass
class Turn:
    # Keep the original words separate from the model's rewritten tool input.
    text: str
    proposal: Transfer | None = None


current_turn: ContextVar[Turn | None] = ContextVar("current_turn", default=None)


@dataclass
class Conversation:
    history: InMemoryChatMessageHistory = field(default_factory=InMemoryChatMessageHistory)
    pending: Transfer | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_used: float = field(default_factory=monotonic)

    def remember(self, question: str, answer: str) -> None:
        self.history.add_messages([HumanMessage(content=question), AIMessage(content=answer)])
        del self.history.messages[:-2 * MAX_EXCHANGES]
        self.last_used = monotonic()


_sessions: dict[UUID, Conversation] = {}


def conversation(session_id: UUID | None) -> Conversation:
    """Called on the event loop. Requests without a session remain independent."""
    if session_id is None:
        return Conversation()
    now = monotonic()
    for key, chat in list(_sessions.items()):
        if not chat.lock.locked() and now - chat.last_used >= IDLE_SECONDS:
            del _sessions[key]
    if session_id not in _sessions:
        if len(_sessions) >= MAX_SESSIONS:
            idle = [key for key, chat in _sessions.items() if not chat.lock.locked()]
            if not idle:
                raise RuntimeError("All conversation slots are in use")
            del _sessions[min(idle, key=lambda key: _sessions[key].last_used)]
        _sessions[session_id] = Conversation()
    return _sessions[session_id]


async def clear_conversation(session_id: UUID) -> None:
    chat = _sessions.get(session_id)
    if chat is not None:
        async with chat.lock:
            chat.history.clear()
            chat.pending = None
            if _sessions.get(session_id) is chat:
                del _sessions[session_id]
