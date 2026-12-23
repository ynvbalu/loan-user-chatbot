"""Deterministic routing shared by the isolated review graphs."""

from dataclasses import dataclass
from typing import Literal, TypedDict
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from src.core.turn_deadline import remaining


Worker = Literal["intake", "policy", "retrieve", "assess", "extract", "exceptions"]
Terminal = Literal["needs_evidence", "draft", "cite", "insufficient", "manual_review", "show_fields"]
Finding = Literal["missing_items", "file_complete", "policy_timeout", "policy_ready",
                  "no_passages", "invalid_passages", "passages_found", "verified", "unsupported", "unverified",
                  "fields_ready", "fields_incomplete", "checklist_ready", "incomplete_checklist", "review_ready"]


@dataclass(frozen=True)
class Observation:
    worker: Worker
    finding: Finding
    attempt: int = 1


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid", revalidate_instances="always",
                              hide_input_in_errors=True)


class Decision(Contract):
    step: Worker | Terminal
    reason: Finding | Literal["sample_selected", "source_selected", "application_validated", "intake_validated",
                              "policy_verified", "no_progress",
                              "invalid_transition", "step_limit", "call_limit", "retry_exhausted"]


class Assignment(Contract):
    """Only this opaque binding accompanies the specialist's task."""
    case_id: UUID
    revision: int = Field(ge=1)
    worker: Worker
    attempt: int = Field(ge=1, le=2)


class Check(Contract):
    worker: Worker
    input_valid: bool
    output_valid: bool
    count: int | None = Field(default=None, ge=0, le=5)


class ValidationSummary(Contract):
    revision: int = Field(ge=1)
    checks: tuple[Check, ...]


class ReviewState(Contract):
    """Private to a single invocation. No credentials, history or transfer data."""
    case_id: UUID = Field(default_factory=uuid4, repr=False)
    session_id: UUID = Field(repr=False)
    request_id: UUID = Field(repr=False)
    revision: int = Field(default=1, ge=1)
    decisions: tuple[Decision, ...] = ()
    observation: Observation | None = None
    checks: tuple[Check, ...] = ()

    def assignment(self, worker: Worker) -> Assignment:
        remaining()
        if (len(self.decisions) != len(self.checks) + 1 or self.decisions[-1].step != worker):
            raise ValueError("Unexpected specialist")
        return Assignment(case_id=self.case_id, revision=self.revision, worker=worker,
                          attempt=sum(d.step == worker for d in self.decisions))

    def complete(self, task: Assignment, finding: Finding | None, *, input_valid: bool = True,
                 count: int | None = None) -> "ReviewState":
        if task != self.assignment(task.worker):
            raise ValueError("Stale specialist result")
        valid = finding not in (None, "invalid_passages", "unverified")
        check = Check(worker=task.worker, input_valid=input_valid, output_valid=valid, count=count)
        observed = Observation(task.worker, finding, task.attempt) if finding else None
        return self.model_copy(update={"observation": observed, "checks": (*self.checks, check)})

    def summary(self) -> ValidationSummary:
        return ValidationSummary(revision=self.revision, checks=self.checks)


class Control(TypedDict):
    case: ReviewState


_NEXT: dict[tuple[Worker, Finding], Worker | Terminal] = {
    ("extract", "fields_ready"): "show_fields",
    ("extract", "fields_incomplete"): "needs_evidence",
    ("extract", "unverified"): "manual_review",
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
    ("exceptions", "missing_items"): "needs_evidence",
    ("exceptions", "review_ready"): "draft",
    ("exceptions", "unverified"): "manual_review",
}
# The sample graph can retry and draft. A live policy assignment can do neither.
_LIVE_POLICY: dict[tuple[Worker, Finding], Worker | Terminal] = {
    ("policy", "checklist_ready"): "cite",
    ("policy", "incomplete_checklist"): "needs_evidence",
    ("policy", "unverified"): "manual_review",
}
_CALLS = {"policy", "retrieve", "assess", "extract", "exceptions"}


@dataclass(frozen=True)
class Supervisor:
    start: Literal["intake", "retrieve", "extract", "policy", "exceptions"]
    max_steps: int
    max_calls: int = 2

    def decide(self, history: tuple[Decision, ...], observation: Observation | None) -> Decision:
        """Reserve a step before it runs. A safety stop never consumes a call."""
        remaining()
        calls = sum(d.step in _CALLS for d in history)
        first_reason = {"intake": "sample_selected", "retrieve": "source_selected",
                        "extract": "application_validated", "policy": "intake_validated",
                        "exceptions": "policy_verified"}[self.start]
        if not history:
            if observation is not None:
                return Decision(step="manual_review", reason="invalid_transition")
            step = self.start
            reason = first_reason
        else:
            last = history[-1].step
            if last not in ("intake", "policy", "retrieve", "assess", "extract", "exceptions"):
                raise ValueError("A terminal review cannot resume")
            transitions = _LIVE_POLICY if self.start == "policy" else _NEXT
            if history[0].step != self.start or history[0].reason != first_reason or any(
                transitions.get((before.step, after.reason)) != after.step
                for before, after in zip(history, history[1:])
            ):
                return Decision(step="manual_review", reason="invalid_transition")
            attempts = sum(d.step == last for d in history)
            if (not isinstance(observation, Observation) or observation.worker != last
                    or type(observation.attempt) is not int or observation.attempt != attempts):
                return Decision(step="manual_review", reason="no_progress")
            reason = observation.finding
            step = transitions.get((last, reason))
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
        case = state["case"]
        decision = self.decide(case.decisions, case.observation)
        return {"case": case.model_copy(update={"decisions": (*case.decisions, decision)})}


def dispatch(state: Control) -> str:
    return state["case"].decisions[-1].step
