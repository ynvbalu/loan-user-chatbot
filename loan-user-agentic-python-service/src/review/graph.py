"""Exercise the review control flow with fixed examples and no external tools."""

from contextvars import Context
from time import monotonic
from typing import Literal
from uuid import uuid4

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from src.core.turn_deadline import Deadline, deadline

from .fixtures import REQUIRED, SCENARIOS
from .models import ReviewStart, Step
from .supervisor import Assignment, Contract, Control, ReviewState, Supervisor, dispatch


# Each work step has one supervisor tick. Leave room to detect END.
RECURSION_LIMIT = 5
TERMINALS = ("needs_evidence", "draft", "manual_review")
SUPERVISOR = Supervisor("intake", max_steps=4)


class IntakeInput(Contract):
    task: Assignment
    documents: tuple[str, ...]


class IntakeOutput(Contract):
    task: Assignment
    missing: tuple[str, ...]


class PolicyInput(Contract):
    task: Assignment
    intake: IntakeOutput
    timeouts: Literal[0, 1, 2]


class PolicyOutput(Contract):
    task: Assignment
    ready: bool


class _State(Control, total=False):
    scenario: str
    intake_result: IntakeOutput
    detail: str


def _intake(request: IntakeInput) -> IntakeOutput:
    return IntakeOutput(task=request.task, missing=tuple(d for d in REQUIRED if d not in request.documents))


def _policy(request: PolicyInput) -> PolicyOutput:
    return PolicyOutput(task=request.task, ready=request.task.attempt > request.timeouts)


def _checked_worker(name, worker):
    def run(state: _State) -> dict:
        case = state["case"]
        task = case.assignment(name)
        documents, timeouts = SCENARIOS[state["scenario"]]
        input_valid = False
        try:
            if name == "intake":
                request = IntakeInput(task=task, documents=documents)
                if len(set(documents)) != len(documents) or not set(documents) <= set(REQUIRED):
                    raise ValueError("Unexpected items")
                input_valid = True
                result = IntakeOutput.model_validate(worker(request))
                if result.task != task or result.missing != tuple(d for d in REQUIRED if d not in documents):
                    raise ValueError("Inconsistent intake")
                count = len(REQUIRED) - len(result.missing)
                finding = "missing_items" if result.missing else "file_complete"
                return {"case": case.complete(task, finding, count=count), "intake_result": result,
                        "detail": f"{count} of {len(REQUIRED)} sample documents present."}

            request = PolicyInput(task=task, intake=state.get("intake_result"), timeouts=timeouts)
            expected = Assignment(case_id=case.case_id, revision=case.revision, worker="intake", attempt=1)
            if request.intake.task != expected or request.intake.missing:
                raise ValueError("Intake incomplete")
            input_valid = True
            result = PolicyOutput.model_validate(worker(request))
            if result.task != task or result.ready != (task.attempt > timeouts):
                raise ValueError("Inconsistent lookup")
            finding = "policy_ready" if result.ready else "policy_timeout"
            detail = "returned the sample checklist" if result.ready else "timed out"
            return {"case": case.complete(task, finding), "detail": f"Policy lookup {task.attempt} {detail}."}
        except ValueError:
            return {"case": case.complete(task, None, input_valid=input_valid),
                    "detail": "The specialist check failed. No result was accepted."}
    return run


def _needs_evidence(state: _State) -> dict:
    return {"detail": f"Request the {', '.join(state['intake_result'].missing)} and its receipt date."}


def _handoff(state: _State) -> dict:
    reason = state["case"].decisions[-1].reason
    detail = {"retry_exhausted": "Policy unavailable", "step_limit": "Step limit reached",
              "call_limit": "Call limit reached"}.get(reason, "Review could not progress")
    return {"detail": f"{detail}. Refer to a reviewer."}


def _compile():
    graph = StateGraph(_State)
    graph.add_node("supervisor", SUPERVISOR.supervise)
    graph.add_node("intake", _checked_worker("intake", _intake))
    graph.add_node("needs_evidence", _needs_evidence)
    graph.add_node("policy", _checked_worker("policy", _policy))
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

    def run(self, scenario: str | ReviewStart) -> tuple[Step, ...]:
        if isinstance(scenario, ReviewStart):
            case = ReviewState(session_id=scenario.session_id, request_id=scenario.request_id)
            scenario = scenario.scenario
        else:
            case = ReviewState(session_id=uuid4(), request_id=uuid4())
        if not isinstance(scenario, str) or scenario not in SCENARIOS:
            raise ValueError("Choose a known review scenario.")
        initial = _State(case=case, scenario=scenario)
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
                            check = data["case"].checks[-1] if "case" in data else None
                            steps.append(Step(node=node, detail=data["detail"], check=check))
            except GraphRecursionError:
                # A streamed terminal update is provisional until END is confirmed.
                if steps and steps[-1].node in TERMINALS:
                    steps.pop()
                steps.append(Step(node="manual_review", detail="Step limit reached. Refer to a reviewer."))
        return tuple(steps)
