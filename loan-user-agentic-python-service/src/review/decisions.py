"""Explicit local reviewer actions. Never exposed as tools to a model."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .supervisor import Contract

MAX_DECISIONS = 32
UUID4_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"


class BriefBinding(Contract):
    brief_id: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)
    revision: int = Field(ge=1)
    hold_version: int = Field(ge=0)
    flag_version: int = Field(ge=0)


class PauseBinding(BriefBinding):
    pause_id: str = Field(pattern=UUID4_PATTERN, repr=False)


class PauseReceipt(PauseBinding):
    extraction_id: UUID
    validation_id: UUID
    status: Literal["awaiting_reviewer"] = "awaiting_reviewer"
    model_calls: Literal[0] = 0
    transfer_cancelled: bool
    replayed: bool


class DecisionRequest(PauseBinding):
    decision_id: str = Field(pattern=UUID4_PATTERN)
    action: Literal["accept", "correct", "escalate"]
    reason: Literal["verified", "application", "holds", "flags", "critical", "policy", "manual"]
    confirmed: bool

    @model_validator(mode="after")
    def explicit_choice(self):
        allowed = {"accept": ("verified",), "correct": ("application", "holds", "flags"),
                   "escalate": ("critical", "policy", "manual")}
        if not self.confirmed or self.reason not in allowed[self.action]:
            raise ValueError("Confirm a supported reviewer action and reason")
        return self


class DecisionReceipt(Contract):
    extraction_id: UUID
    validation_id: UUID
    choice: DecisionRequest
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_calls: Literal[0] = 0
    transfer_cancelled: bool
    replayed: bool = False

    def permits_edit(self, target: str) -> bool:
        return self.choice.action == "correct" and self.choice.reason == target

    def replay(self) -> "DecisionReceipt":
        return self.model_copy(update={"replayed": True, "transfer_cancelled": False})
