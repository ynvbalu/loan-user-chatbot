"""Deterministic routing shared by the two isolated review graphs."""

from dataclasses import dataclass
from typing import Literal, TypedDict

from pydantic import BaseModel

from src.core.turn_deadline import remaining


Worker = Literal["intake", "policy", "retrieve", "assess"]
Terminal = Literal["needs_evidence", "draft", "cite", "insufficient", "manual_review"]
Finding = Literal["missing_items", "file_complete", "policy_timeout", "policy_ready",
                  "no_passages", "invalid_passages", "passages_found", "verified", "unsupported", "unverified"]


@dataclass(frozen=True)
class Observation:
    worker: Worker
    finding: Finding
    attempt: int = 1


class Decision(BaseModel, frozen=True):
    step: Worker | Terminal
    reason: Finding | Literal["sample_selected", "source_selected", "no_progress",
                              "invalid_transition", "step_limit", "call_limit", "retry_exhausted"]


class Control(TypedDict, total=False):
    decisions: tuple[Decision, ...]
    observation: Observation


_NEXT: dict[tuple[Worker, Finding], Worker | Terminal] = {
    ("intake", "missing_items"): "needs_evidence",
    ("intake", "file_complete"): "policy",
    ("policy", "policy_ready"): "draft",
    ("policy", "policy_timeout"): "policy",
    ("retrieve", "no_passages"): "insufficient",
    ("retrieve", "invalid_passages"): "manual_review",
    ("retrieve", "passages_found"): "assess",
    ("assess", "unsupported"): "insufficient",
    ("assess", "verified"): "cite",
    ("assess", "unverified"): "manual_review",
}
_CALLS = {"policy", "retrieve", "assess"}


@dataclass(frozen=True)
class Supervisor:
    start: Literal["intake", "retrieve"]
    max_steps: int
    max_calls: int = 2

    def decide(self, history: tuple[Decision, ...], observation: Observation | None) -> Decision:
        """Reserve a step before it runs. A safety stop never consumes a call."""
        remaining()
        calls = sum(d.step in _CALLS for d in history)
        first_reason = "sample_selected" if self.start == "intake" else "source_selected"
        if not history:
            if observation is not None:
                return Decision(step="manual_review", reason="invalid_transition")
            step = self.start
            reason = first_reason
        else:
            last = history[-1].step
            if last not in ("intake", "policy", "retrieve", "assess"):
                raise ValueError("A terminal review cannot resume")
            if history[0].step != self.start or history[0].reason != first_reason or any(
                _NEXT.get((before.step, after.reason)) != after.step
                for before, after in zip(history, history[1:])
            ):
                return Decision(step="manual_review", reason="invalid_transition")
            attempts = sum(d.step == last for d in history)
            if (not isinstance(observation, Observation) or observation.worker != last
                    or type(observation.attempt) is not int or observation.attempt != attempts):
                return Decision(step="manual_review", reason="no_progress")
            reason = observation.finding
            step = _NEXT.get((last, reason))
            if step is None:
                return Decision(step="manual_review", reason="invalid_transition")
            if last == "policy" and step == "policy" and attempts >= 2:
                return Decision(step="manual_review", reason="retry_exhausted")

        if len(history) >= self.max_steps:
            return Decision(step="manual_review", reason="step_limit")
        if calls + int(step in _CALLS) > self.max_calls:
            return Decision(step="manual_review", reason="call_limit")
        return Decision(step=step, reason=reason)

    def supervise(self, state: Control) -> dict:
        history = state.get("decisions", ())
        decision = self.decide(history, state.get("observation"))
        return {"decisions": (*history, decision)}


def dispatch(state: Control) -> str:
    return state["decisions"][-1].step
