"""Exercise the review control flow with fixed examples and no external tools."""

from contextvars import Context
from time import monotonic

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from src.core.turn_deadline import Deadline, deadline

from .fixtures import REQUIRED, SCENARIOS
from .models import Step
from .supervisor import Control, Observation, Supervisor, dispatch


# Each work step has one supervisor tick. Leave room to detect END.
RECURSION_LIMIT = 5
TERMINALS = ("needs_evidence", "draft", "manual_review")
SUPERVISOR = Supervisor("intake", max_steps=4)


class _State(Control, total=False):
    documents: tuple[str, ...]
    timeouts: int
    attempts: int
    missing: tuple[str, ...]
    detail: str


def _intake(state: _State) -> dict:
    missing = tuple(item for item in REQUIRED if item not in state["documents"])
    count = len(REQUIRED) - len(missing)
    return {"observation": Observation("intake", "missing_items" if missing else "file_complete"),
            "missing": missing, "detail": f"{count} of {len(REQUIRED)} sample documents present."}


def _needs_evidence(state: _State) -> dict:
    return {"detail": f"Request the {', '.join(state['missing'])} and its receipt date."}


def _policy(state: _State) -> dict:
    attempt = state["attempts"] + 1
    ready = attempt > state["timeouts"]
    result = "returned the sample checklist" if ready else "timed out"
    return {"observation": Observation("policy", "policy_ready" if ready else "policy_timeout", attempt),
            "attempts": attempt, "detail": f"Policy lookup {attempt} {result}."}


def _handoff(state: _State) -> dict:
    reason = state["decisions"][-1].reason
    detail = {"retry_exhausted": "Policy unavailable", "step_limit": "Step limit reached",
              "call_limit": "Call limit reached"}.get(reason, "Review could not progress")
    return {"detail": f"{detail}. Refer to a reviewer."}


def _compile():
    graph = StateGraph(_State)
    graph.add_node("supervisor", SUPERVISOR.supervise)
    graph.add_node("intake", _intake)
    graph.add_node("needs_evidence", _needs_evidence)
    graph.add_node("policy", _policy)
    graph.add_node("draft", lambda _: {"detail": "Sample brief ready for human review."})
    graph.add_node("manual_review", _handoff)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", dispatch, ["intake", "policy", *TERMINALS])
    graph.add_edge("intake", "supervisor")
    graph.add_edge("policy", "supervisor")
    for terminal in TERMINALS:
        graph.add_edge(terminal, END)
    return graph.compile(name="scripted_file_review")


class ReviewGraph:
    """Reuse a compiled graph, never a previous run's state or chat session."""

    def __init__(self):
        self._graph = _compile()

    def run(self, scenario: str) -> tuple[Step, ...]:
        if not isinstance(scenario, str) or scenario not in SCENARIOS:
            raise ValueError("Choose a known review scenario.")
        documents, timeouts = SCENARIOS[scenario]
        initial = _State(documents=documents, timeouts=timeouts, attempts=0)
        # LangChain propagates callbacks and metadata through context variables
        # independently of LangSmith tracing. Keep the entire stream local.
        context = Context()
        context.run(deadline.set, deadline.get() or Deadline(monotonic() + 60))
        return context.run(self._execute, initial)

    def _execute(self, initial: _State) -> tuple[Step, ...]:
        steps = []
        # Derive the demonstration from actual node updates. Keep it offline
        # even on a developer machine with environment-based tracing enabled.
        with tracing_context(enabled=False):
            try:
                config = {"recursion_limit": 2 * RECURSION_LIMIT}
                for update in self._graph.stream(initial, config, stream_mode="updates"):
                    for node, data in update.items():
                        if node != "supervisor":
                            # LangGraph streams None for an empty update. Let the
                            # supervisor detect the stale observation and stop.
                            detail = (data or {}).get("detail") or "No result returned."
                            steps.append(Step(node=node, detail=detail))
            except GraphRecursionError:
                # A streamed terminal update is provisional until END is confirmed.
                if steps and steps[-1].node in TERMINALS:
                    steps.pop()
                steps.append(Step(node="manual_review", detail="Step limit reached. Refer to a reviewer."))
        return tuple(steps)
