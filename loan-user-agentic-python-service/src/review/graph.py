"""Exercise the review control flow with fixed examples and no external tools."""

from contextvars import Context
from typing import TypedDict

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import BaseModel

from .fixtures import REQUIRED, SCENARIOS


# LangGraph needs one more tick to detect END after the fourth node update.
RECURSION_LIMIT = 5
TERMINALS = ("needs_evidence", "draft", "manual_review")


class Step(BaseModel, frozen=True):
    node: str
    detail: str


class _State(TypedDict, total=False):
    documents: tuple[str, ...]
    timeouts: int
    attempts: int
    missing: tuple[str, ...]
    policy_ready: bool
    detail: str


def _intake(state: _State) -> dict:
    missing = tuple(item for item in REQUIRED if item not in state["documents"])
    count = len(REQUIRED) - len(missing)
    return {"missing": missing, "detail": f"{count} of {len(REQUIRED)} sample documents present."}


def _needs_evidence(state: _State) -> dict:
    return {"detail": f"Request the {', '.join(state['missing'])} and its receipt date."}


def _policy(state: _State) -> dict:
    attempt = state["attempts"] + 1
    ready = attempt > state["timeouts"]
    result = "returned the sample checklist" if ready else "timed out"
    return {"attempts": attempt, "policy_ready": ready, "detail": f"Policy lookup {attempt} {result}."}


def _after_policy(state: _State) -> str:
    if state["policy_ready"]:
        return "draft"
    return "policy" if state["attempts"] < 2 else "manual_review"


def _compile():
    graph = StateGraph(_State)
    graph.add_node("intake", _intake)
    graph.add_node("needs_evidence", _needs_evidence)
    graph.add_node("policy", _policy)
    graph.add_node("draft", lambda _: {"detail": "Sample brief ready for human review."})
    graph.add_node("manual_review", lambda _: {"detail": "Policy unavailable. Refer to a reviewer."})
    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", lambda s: "needs_evidence" if s["missing"] else "policy",
                                ["needs_evidence", "policy"])
    graph.add_conditional_edges("policy", _after_policy, ["policy", "draft", "manual_review"])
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
        return Context().run(self._execute, initial)

    def _execute(self, initial: _State) -> tuple[Step, ...]:
        steps = []
        # Derive the demonstration from actual node updates. Keep it offline
        # even on a developer machine with environment-based tracing enabled.
        with tracing_context(enabled=False):
            try:
                config = {"recursion_limit": RECURSION_LIMIT}
                for update in self._graph.stream(initial, config, stream_mode="updates"):
                    for node, data in update.items():
                        steps.append(Step(node=node, detail=data["detail"]))
            except GraphRecursionError:
                # A streamed terminal update is provisional until END is confirmed.
                if steps and steps[-1].node in TERMINALS:
                    steps.pop()
                steps.append(Step(node="manual_review", detail="Step limit reached. Refer to a reviewer."))
        return tuple(steps)
