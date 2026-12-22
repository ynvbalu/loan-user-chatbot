"""Request-local token counts and elapsed times for model and tool calls."""
from contextlib import contextmanager
from contextvars import Context, ContextVar
from dataclasses import dataclass, field
from decimal import Decimal
from threading import Lock
from time import perf_counter_ns
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from src.config.pricing import TextRates
from src.core.models import RequestMetrics


def _ms(ns: int) -> float:
    return round(ns / 1_000_000, 3)


@dataclass
class _Run:
    started: int = field(default_factory=lambda: perf_counter_ns())
    ended: int | None = None
    tokens: tuple[int, int, int] | None = None
    cost: Decimal | None = None

    def elapsed(self, now: int) -> int:
        # A worker may still be running when the request times out.
        return (now if self.ended is None else self.ended) - self.started


class UsageTracker:
    def __init__(self, rates: TextRates | None = None):
        self._rates = rates
        self._lock = Lock()
        self._started = perf_counter_ns()
        self._calls: dict[UUID, _Run] = {}
        self._tools: list[_Run] = []

    def start(self, run_id: UUID) -> None:
        with self._lock:
            if run_id not in self._calls:
                self._calls[run_id] = _Run()

    def report(self, run_id: UUID, usage: dict | None) -> None:
        with self._lock:
            run = self._calls.get(run_id)
            if run is None or run.ended is not None:
                return
            run.ended = perf_counter_ns()
            if not isinstance(usage, dict):
                return
            counts = (usage.get("input_tokens"), usage.get("output_tokens"), usage.get("total_tokens"))
            if any(type(n) is not int or n < 0 for n in counts):
                return
            if counts[0] + counts[1] == counts[2]:
                run.tokens = counts
                if self._rates is not None:
                    run.cost = self._rates.estimate(usage)

    @contextmanager
    def tool(self):
        with self._lock:
            run = _Run()
            self._tools.append(run)
        try:
            yield
        finally:
            with self._lock:
                run.ended = perf_counter_ns()

    def snapshot(self) -> RequestMetrics:
        with self._lock:
            now = perf_counter_ns()
            calls = len(self._calls)
            reports = [run.tokens for run in self._calls.values() if run.tokens is not None]
            costs = [run.cost for run in self._calls.values() if run.cost is not None]
            model_ns = sum(run.elapsed(now) for run in self._calls.values())
            tool_ns = sum(run.elapsed(now) for run in self._tools)
            tool_calls = len(self._tools)
        if not calls:
            status = "no_calls"
        elif not reports:
            status = "unavailable"
        else:
            status = "complete" if len(reports) == calls else "partial"
        totals = [sum(r[i] for r in reports) for i in range(3)] if reports or not calls else [None] * 3
        # Never present a subtotal from incomplete usage as the full request cost.
        cost = None
        if not calls:
            cost_status, cost = "no_calls", 0.0
        elif len(reports) != calls:
            cost_status = "incomplete_usage"
        elif self._rates is None:
            cost_status = "unpriced_model"
        elif len(costs) != calls:
            cost_status = "unsupported_usage"
        else:
            cost_status, cost = "estimated", float(sum(costs))
        return RequestMetrics(
            cost_status=cost_status, estimated_cost_usd=cost,
            model_calls=calls, reported_calls=len(reports), usage_status=status,
            input_tokens=totals[0], output_tokens=totals[1], total_tokens=totals[2],
            latency_ms=_ms(now - self._started), model_latency_ms=_ms(model_ns),
            tool_latency_ms=_ms(tool_ns), tool_calls=tool_calls,
        )


_current: ContextVar[UsageTracker | None] = ContextVar("usage_tracker", default=None)


def usage_context() -> Context:
    """Share the request's counters without inheriting a caller's tracing callbacks."""
    context = Context()
    context.run(_current.set, _current.get())
    return context


@contextmanager
def track_usage(rates: TextRates | None = None):
    tracker = UsageTracker(rates)
    token = _current.set(tracker)
    try:
        yield tracker
    finally:
        _current.reset(token)


@contextmanager
def measure_tool():
    tracker = _current.get()
    if tracker is None:
        yield
    else:
        with tracker.tool():
            yield


class TokenCallback(BaseCallbackHandler):
    """Shared client callback. Never retain prompts, completions or raw provider metadata."""
    run_inline = True

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        tracker = _current.get()
        if tracker is not None:
            tracker.start(run_id)

    def on_llm_end(self, response: LLMResult, *, run_id, **kwargs):
        tracker = _current.get()
        if tracker is None:
            return
        # The client requests one completion. LangChain merges streaming chunks here.
        choices = response.generations[0] if response.generations else []
        message = getattr(choices[0], "message", None) if choices else None
        tracker.report(run_id, getattr(message, "usage_metadata", None))

    def on_llm_error(self, error, *, run_id, **kwargs):
        tracker = _current.get()
        if tracker is not None:
            tracker.report(run_id, None)
