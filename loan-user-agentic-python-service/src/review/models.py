"""Public review types that do not load LangGraph or a provider."""

from uuid import UUID

from pydantic import BaseModel, field_validator

from .fixtures import SCENARIOS
from .supervisor import Check


class Step(BaseModel, frozen=True):
    node: str
    detail: str
    check: Check | None = None


class ReviewStart(BaseModel, extra="forbid"):
    session_id: UUID
    request_id: UUID
    scenario: str

    @field_validator("scenario")
    @classmethod
    def known_sample(cls, value: str) -> str:
        if value not in SCENARIOS:
            raise ValueError("Unknown sample")
        return value


class ReviewResult(BaseModel, frozen=True):
    request_id: UUID
    scenario: str
    transfer_cancelled: bool
    steps: tuple[Step, ...]
