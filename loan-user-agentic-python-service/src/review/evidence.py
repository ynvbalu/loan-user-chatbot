"""Read-only LangGraph review of one public source, independent of sample files."""

from time import monotonic

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from src.core import financial_chat, retrieval_details
from src.core.models import ChatResponse, FinancialSource
from src.core.token_usage import usage_context
from src.core.turn_deadline import Deadline, deadline, remaining
from src.rag import chat

from .supervisor import Control, Decision, Observation, Supervisor, dispatch

SUPERVISOR = Supervisor("retrieve", max_steps=3)


class _State(Control, total=False):
    text: str
    source: FinancialSource
    report: dict
    verified: ChatResponse
    answer: ChatResponse


def _retrieve(state: _State):
    remaining()
    report = financial_chat.retrieve(state["text"], state["source"])
    hits = report.get("candidates") if isinstance(report, dict) else None
    if not financial_chat.valid_review_passages(hits, state["source"]):
        return {"observation": Observation("retrieve", "invalid_passages")}
    return {"report": report, "observation": Observation("retrieve", "passages_found" if hits else "no_passages")}


def _assess(state: _State):
    remaining()
    report = state["report"]
    hits = report["candidates"]
    decision, chosen = financial_chat.assess(state["text"], hits, *chat.client())
    if decision == "abstain" and not chosen:
        return {"observation": Observation("assess", "unsupported")}
    # A model label alone must never authorize the citation node.
    if (decision == "supported" and isinstance(chosen, list) and chosen
            and all(type(i) is int and 0 <= i < len(hits) for i in chosen)
            and len(set(chosen)) == len(chosen)):
        try:
            answer = financial_chat.format_selection(state["source"], hits, decision, chosen,
                                                      report.get("prompt_tokens"))
        except (ValueError, KeyError, TypeError):
            pass
        else:
            return {"observation": Observation("assess", "verified"), "verified": answer}
    return {"observation": Observation("assess", "unverified")}


def _insufficient(state: _State):
    return {"answer": financial_chat.format_selection(state["source"], [], "abstain", [], None)}


def _handoff(_: _State):
    return {"answer": ChatResponse(status="MESSAGE", tool_used=financial_chat.TOOL,
                                   message="Review stopped without verified evidence. Check the source manually.")}


class EvidenceGraph:
    def __init__(self):
        graph = StateGraph(_State)
        graph.add_node("supervisor", SUPERVISOR.supervise)
        graph.add_node("retrieve", _retrieve)
        graph.add_node("assess", _assess)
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

    def run(self, text: str, source: FinancialSource) -> tuple[ChatResponse, tuple[Decision, ...]]:
        context = usage_context()
        context.run(deadline.set, deadline.get() or Deadline(monotonic() + 60))
        context.run(retrieval_details.current.set, retrieval_details.current.get())
        return context.run(self._execute, {"text": text, "source": source})

    def _execute(self, initial: _State):
        with tracing_context(enabled=False):
            result = self.graph.invoke(initial, {"recursion_limit": 7})
        remaining()
        return result["answer"], result["decisions"]
