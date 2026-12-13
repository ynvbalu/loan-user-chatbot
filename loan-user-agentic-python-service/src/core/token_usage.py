"""Per-request counts from completed LangChain model runs, independent of prompt estimates."""
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from src.core.models import TokenUsage


class UsageTracker:
    def __init__(self):
        self._lock = Lock()
        self._calls: dict[UUID, tuple[int, int, int] | None] = {}

    def start(self, run_id: UUID) -> None:
        with self._lock:
            self._calls.setdefault(run_id, None)

    def report(self, run_id: UUID, usage: dict | None) -> None:
        if not isinstance(usage, dict):
            return
        counts = tuple(usage.get(key) for key in ("input_tokens", "output_tokens", "total_tokens"))
        if any(type(n) is not int or n < 0 for n in counts):
            return
        if counts[0] + counts[1] != counts[2]:
            return
        with self._lock:
            if run_id in self._calls and self._calls[run_id] is None:
                self._calls[run_id] = counts

    def snapshot(self) -> TokenUsage:
        with self._lock:
            calls = len(self._calls)
            reports = [counts for counts in self._calls.values() if counts is not None]
        if not calls:
            status = "no_calls"
        elif not reports:
            status = "unavailable"
        else:
            status = "complete" if len(reports) == calls else "partial"
        totals = [sum(r[i] for r in reports) for i in range(3)] if reports or not calls else [None] * 3
        return TokenUsage(model_calls=calls, reported_calls=len(reports), usage_status=status,
                          input_tokens=totals[0], output_tokens=totals[1], total_tokens=totals[2])


_current: ContextVar[UsageTracker | None] = ContextVar("usage_tracker", default=None)


@contextmanager
def track_usage():
    tracker = UsageTracker()
    token = _current.set(tracker)
    try:
        yield tracker
    finally:
        _current.reset(token)


class TokenCallback(BaseCallbackHandler):
    """Shared client callback. Never retain prompts, completions or raw provider metadata."""
    run_inline = True

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        tracker = _current.get()
        if tracker is not None:
            tracker.start(run_id)

    def on_llm_end(self, response: LLMResult, *, run_id, **kwargs):
        tracker = _current.get()
        if tracker is None or not response.generations or not response.generations[0]:
            return
        # The client requests one completion. LangChain merges streaming chunks here.
        message = getattr(response.generations[0][0], "message", None)
        tracker.report(run_id, getattr(message, "usage_metadata", None))
