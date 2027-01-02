"""One private LangGraph checkpoint for a single verified review brief."""
from contextvars import Context
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context

from .decisions import BriefBinding, DecisionRequest, PauseBinding


class _State(TypedDict, total=False):
    binding: dict
    choice: dict


def _review(state: _State) -> _State:
    # LangGraph restarts this node on resume. Keep it free of side effects.
    answer = interrupt({"kind": "review_decision", **state["binding"]})
    choice = DecisionRequest.model_validate(answer)
    if choice.model_dump(include=set(PauseBinding.model_fields)) != state["binding"]:
        raise ValueError("Decision does not match the paused evidence")
    return {"choice": choice.model_dump()}


class ReviewPause:
    """Owned by the extraction receipt. The browser never supplies a thread or interrupt ID."""

    def __init__(self, binding: BriefBinding):
        graph = StateGraph(_State)
        graph.add_node("reviewer", _review)
        graph.add_edge(START, "reviewer")
        graph.add_edge("reviewer", END)
        self._graph = graph.compile(checkpointer=InMemorySaver(), name="human_review")
        self._config = {"configurable": {"thread_id": str(uuid4())}}
        # A fresh pause can follow a failed resume on the same evidence. Give
        # each form a public correlation ID separate from LangGraph's IDs.
        self.binding = PauseBinding(**binding.model_dump(), pause_id=str(uuid4()))
        data = self.binding.model_dump()
        result = Context().run(self._invoke, {"binding": data})
        pauses = result.get("__interrupt__", ())
        if (len(pauses) != 1 or pauses[0].value != {"kind": "review_decision", **data}
                or "choice" in result):
            raise ValueError("Expected one reviewer interrupt")
        self._interrupt_id = pauses[0].id

    def _invoke(self, value):
        with tracing_context(enabled=False):
            return self._graph.invoke(value, self._config)

    def resume(self, choice: DecisionRequest) -> DecisionRequest:
        command = Command(resume={self._interrupt_id: choice.model_dump()})
        result = Context().run(self._invoke, command)
        if result.get("__interrupt__") or result.get("binding") != self.binding.model_dump():
            raise ValueError("Review did not finish on the expected evidence")
        confirmed = DecisionRequest.model_validate(result.get("choice"))
        if confirmed != choice:
            raise ValueError("Review returned a different choice")
        return confirmed
