"""Public review types that do not load LangGraph or a provider."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from .fixtures import SCENARIOS
from .pdf_check import MAX_BYTES, MAX_PAGES
from .supervisor import Check, Contract


class PdfCheck(Contract):
    outcome: Literal["valid", "invalid_pdf", "encrypted", "too_many_pages", "no_text"]
    pages: int | None = Field(default=None, ge=1, le=MAX_PAGES)
    unreadable_pages: tuple[int, ...] = ()

    @model_validator(mode="after")
    def consistent(self):
        if ((self.pages is not None) != (self.outcome in ("valid", "no_text"))
                or bool(self.unreadable_pages) != (self.outcome == "no_text")
                or tuple(sorted(set(self.unreadable_pages))) != self.unreadable_pages
                or any(not 1 <= page <= (self.pages or 0) for page in self.unreadable_pages)):
            raise ValueError("Invalid PDF check")
        return self


class ApplicationResult(Contract):
    request_id: UUID
    byte_count: int = Field(ge=1, le=MAX_BYTES)
    check: PdfCheck
    transfer_cancelled: bool
    replayed: bool = False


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
