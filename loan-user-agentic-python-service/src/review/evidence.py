"""Read-only LangGraph review of one public source, independent of sample files."""

from time import monotonic
from uuid import UUID, uuid4

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from src.core import financial_chat, retrieval_details
from src.core.models import ChatResponse, FinancialSource
from src.core.token_usage import usage_context
from src.core.turn_deadline import Deadline, deadline, remaining
from src.rag import chat

from .public_contracts import AssessmentInput, AssessmentOutput, Question, RetrievalInput, RetrievalOutput
from .supervisor import Control, ReviewState, Supervisor, dispatch

SUPERVISOR = Supervisor("retrieve", max_steps=3)


class _State(Control, total=False):
    question: Question
    evidence: RetrievalOutput
    verified: ChatResponse
    answer: ChatResponse


def _retrieve(request: RetrievalInput) -> RetrievalOutput:
    remaining()
    question = request.question
    report = financial_chat.retrieve(question.text, question.source)
    return RetrievalOutput.from_report(request, report)


def _assess(request: AssessmentInput) -> AssessmentOutput:
    remaining()
    hits = request.evidence.passages()
    raw = financial_chat.assess(request.question.text, hits, *chat.client())
    if (hits != request.evidence.passages() or not isinstance(raw, tuple) or len(raw) != 2
            or not isinstance(raw[1], list)):
        raise ValueError("Unexpected assessment result")
    return AssessmentOutput(task=request.task, decision=raw[0], chosen=tuple(raw[1]))


def _checked_retrieval(worker):
    def run(state: _State) -> dict:
        case = state["case"]
        task = case.assignment("retrieve")
        input_valid = False
        try:
            request = RetrievalInput(task=task, question=state["question"])
            input_valid = True
            raw = worker(request)
            if not raw:
                return {"case": case.complete(task, None)}
            evidence = RetrievalOutput.model_validate(raw)
            if evidence.task != task or evidence.source != request.question.source:
                raise ValueError("Mismatched retrieval")
        except (ValueError, KeyError, TypeError):
            return {"case": case.complete(task, "invalid_passages", input_valid=input_valid)}
        count = len(evidence.candidates)
        finding = "passages_found" if count else "no_passages"
        return {"case": case.complete(task, finding, count=count), "evidence": evidence}
    return run


def _checked_assessment(worker):
    def run(state: _State) -> dict:
        case = state["case"]
        task = case.assignment("assess")
        input_valid = False
        try:
            request = AssessmentInput(task=task, question=state["question"], evidence=state["evidence"])
            input_valid = True
            result = AssessmentOutput.model_validate(worker(request))
            evidence = request.evidence
            if result.task != task or any(i >= len(evidence.candidates) for i in result.chosen):
                raise ValueError("Mismatched evidence selection")
            if result.decision == "abstain":
                return {"case": case.complete(task, "unsupported", count=0)}
            # Only server-owned passages can be rendered. No model text or URLs.
            answer = financial_chat.format_selection(evidence.source, evidence.passages(), result.decision,
                                                      list(result.chosen), evidence.prompt_tokens)
            return {"case": case.complete(task, "verified", count=len(result.chosen)), "verified": answer}
        except (ValueError, KeyError, TypeError, IndexError):
            return {"case": case.complete(task, "unverified", input_valid=input_valid)}
    return run


def _insufficient(state: _State):
    return {"answer": financial_chat.format_selection(state["question"].source, [], "abstain", [], None)}


def _handoff(_: _State):
    return {"answer": ChatResponse(status="MESSAGE", tool_used=financial_chat.TOOL,
                                   message="Review stopped without verified evidence. Check the source manually.")}


class EvidenceGraph:
    def __init__(self):
        graph = StateGraph(_State)
        graph.add_node("supervisor", SUPERVISOR.supervise)
        graph.add_node("retrieve", _checked_retrieval(_retrieve))
        graph.add_node("assess", _checked_assessment(_assess))
        graph.add_node("cite", lambda state: {"answer": state["verified"]})
        graph.add_node("insufficient", _insufficient)
        graph.add_node("manual_review", _handoff)
        terminals = ["cite", "insufficient", "manual_review"]
        graph.add_edge(START, "supervisor")
        graph.add_conditional_edges("supervisor", dispatch, ["retrieve", "assess", *terminals])
        graph.add_edge("retrieve", "supervisor")
        graph.add_edge("assess", "supervisor")
        for terminal in terminals:
            graph.add_edge(terminal, END)
        self.graph = graph.compile(name="public_evidence_review")

    def run(self, text: str, source: FinancialSource, *, session_id: UUID | None = None,
            request_id: UUID | None = None) -> tuple[ChatResponse, ReviewState]:
        context = usage_context()
        context.run(deadline.set, deadline.get() or Deadline(monotonic() + 60))
        context.run(retrieval_details.current.set, retrieval_details.current.get())
        case = ReviewState(session_id=session_id or uuid4(), request_id=request_id or uuid4())
        initial = _State(case=case, question=Question(source=source, text=text))
        return context.run(self._execute, initial)

    def _execute(self, initial: _State):
        with tracing_context(enabled=False):
            result = self.graph.invoke(initial, {"recursion_limit": 7})
        remaining()
        return result["answer"], result["case"]
