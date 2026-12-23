"""Public, revision-bound policy receipts. Only local citations may be displayed."""
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .supervisor import Contract, Decision, ValidationSummary


class PolicyRequest(Contract):
    revision: int = Field(ge=1)


class Clause(Contract):
    document_id: str
    version: str
    section: str
    page: int = Field(ge=1)
    heading: str
    quote: str = Field(min_length=12, max_length=900)


class ReceiptItem(Contract):
    name: str
    received: str | None
    page: int | None


class Checklist(Contract):
    product: str
    product_page: int
    owner: str
    items: tuple[ReceiptItem, ...] = Field(min_length=3, max_length=7)
    business_days: int | None
    as_of: str
    clauses: tuple[Clause, ...]


class PolicyResult(PolicyRequest):
    extraction_id: UUID
    validation_id: UUID
    checklist: Checklist | None = Field(repr=False)
    issue: Literal["unsupported_product", "unavailable_rules", "uncertain_receipt", "unverified"] | None
    decisions: tuple[Decision, Decision]
    validation: ValidationSummary
    model_calls: int = Field(ge=0, le=1)
    transfer_cancelled: bool
    replayed: bool = False

    @model_validator(mode="after")
    def consistent(self):
        checks = self.validation.checks
        if (self.validation.revision != self.revision or len(checks) != 1 or checks[0].worker != "policy"
                or checks[0].output_valid != bool(self.checklist) or bool(self.issue) == bool(self.checklist)
                or self.replayed and (self.model_calls or self.transfer_cancelled)):
            raise ValueError("Unexpected policy receipt")
        end = Decision(step="manual_review", reason="unverified")
        if self.checklist:
            report = self.checklist
            complete = all(i.received for i in report.items)
            if (not checks[0].input_valid or not (self.replayed or self.model_calls)
                    or bool(report.business_days) != complete or len(report.clauses) != (4 if complete else 2)
                    or any(bool(i.page) != bool(i.received) for i in report.items)):
                raise ValueError("Incomplete policy support")
            end = (Decision(step="cite", reason="checklist_ready") if complete else
                   Decision(step="needs_evidence", reason="incomplete_checklist"))
        if self.decisions != (Decision(step="policy", reason="intake_validated"), end):
            raise ValueError("Unexpected policy route")
        return self
