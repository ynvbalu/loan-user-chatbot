"""Read-only LangGraph review of one public source, independent of sample files."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from src.core import financial_chat, retrieval_details
from src.core.models import ChatResponse, FinancialSource
from src.core.token_usage import usage_context
from src.core.turn_deadline import deadline, remaining
from src.rag import chat


class _State(TypedDict, total=False):
    text: str
    source: FinancialSource
    report: dict
    decision: str
    chosen: list[int]
    answer: ChatResponse


def _retrieve(state: _State):
    remaining()
    return {"report": financial_chat.retrieve(state["text"], state["source"])}


def _assess(state: _State):
    remaining()
    hits = state["report"]["candidates"]
    decision, chosen = financial_chat.assess(state["text"], hits, *chat.client())
    if decision not in ("supported", "abstain", "empty_scope"):
        raise ValueError("Evidence could not be validated")
    return {"decision": decision, "chosen": chosen}


def _finish(state: _State):
    remaining()
    report = state["report"]
    answer = financial_chat.format_selection(state["source"], report["candidates"], state["decision"],
                                              state["chosen"], report.get("prompt_tokens"))
    return {"answer": answer}


class EvidenceGraph:
    def __init__(self):
        graph = StateGraph(_State)
        graph.add_node("retrieve", _retrieve)
        graph.add_node("assess", _assess)
        graph.add_node("cite", _finish)
        graph.add_node("insufficient", _finish)
        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "assess")
        graph.add_conditional_edges("assess", lambda s: "cite" if s["decision"] == "supported"
                                    else "insufficient", ["cite", "insufficient"])
        graph.add_edge("cite", END)
        graph.add_edge("insufficient", END)
        self.graph = graph.compile(name="public_evidence_review")

    def run(self, text: str, source: FinancialSource) -> tuple[ChatResponse, tuple[str, ...]]:
        context = usage_context()
        context.run(deadline.set, deadline.get())
        context.run(retrieval_details.current.set, retrieval_details.current.get())
        return context.run(self._execute, {"text": text, "source": source})

    def _execute(self, initial: _State):
        steps = []
        answer = None
        with tracing_context(enabled=False):
            for update in self.graph.stream(initial, {"recursion_limit": 5}, stream_mode="updates"):
                for node, values in update.items():
                    steps.append(node)
                    if node in ("cite", "insufficient"):
                        answer = values["answer"]
        if answer is None:
            raise ValueError("Incomplete evidence review")
        return answer, tuple(steps)
