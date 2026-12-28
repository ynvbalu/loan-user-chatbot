"""Revision-bound exception findings. No free-form model output reaches the browser."""
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .holds import HoldRegister, calendar
from .policy_models import Checklist, PolicyRequest, PolicyResult, ReceiptItem
from .supervisor import Contract, Decision, ValidationSummary


class Recommendation(Contract):
    action: Literal["request_receipts", "check_documents", "manual_review"]
    missing: list[str] = Field(max_length=5)
    supporting_rule: Literal["if_missing", "all_required", "none"]


class SourceRef(Contract):
    document_id: str
    version: str
    section: str
    page: int = Field(ge=1)


class ExceptionDraft(Contract):
    product: str
    product_page: int
    items: tuple[ReceiptItem, ...]
    recommendation: Recommendation
    sources: tuple[SourceRef, ...]
    day_zero: str | None
    counted_days: tuple[str, ...]
    baseline: str | None
    excluded_days: tuple[str, ...]
    hold_register: HoldRegister | None = Field(serialization_alias="register")

    @classmethod
    def from_checklist(cls, report: Checklist, register: HoldRegister | None = None) -> "ExceptionDraft":
        missing = [item.name for item in report.items if item.received is None]
        days, excluded, baseline = (), (), None
        if missing and register:
            raise ValueError("Complete receipts required before applying holds")
        if not missing:
            if not report.complete_date or not report.business_days:
                raise ValueError("Missing clock evidence")
            days, excluded = calendar(report.complete_date, report.business_days, register)
            baseline = calendar(report.complete_date, report.business_days, None)[0][-1] if excluded else days[-1]
        return cls(
            product=report.product, product_page=report.product_page, items=report.items,
            recommendation=Recommendation(action="request_receipts" if missing else "check_documents",
                                          missing=missing, supporting_rule="if_missing" if missing else "all_required"),
            sources=tuple(SourceRef(document_id=c.document_id, version=c.version, section=c.section, page=c.page)
                          for c in report.clauses),
            day_zero=report.complete_date, counted_days=days, baseline=baseline,
            excluded_days=excluded, hold_register=register,
        )


class ExceptionResult(PolicyRequest):
    extraction_id: UUID
    validation_id: UUID
    draft: ExceptionDraft | None = Field(repr=False)
    decisions: tuple[Decision, Decision]
    validation: ValidationSummary
    model_calls: int = Field(ge=0, le=1)
    transfer_cancelled: bool
    replayed: bool = False

    @model_validator(mode="after")
    def consistent(self):
        checks = self.validation.checks
        if (len(checks) != 1 or self.validation.revision != self.revision
                or checks[0].worker != "exceptions" or not checks[0].input_valid
                or checks[0].output_valid != bool(self.draft)
                or checks[0].count != (len(self.draft.items) if self.draft else None)
                or self.replayed and (self.model_calls or self.transfer_cancelled)
                or self.draft and not self.replayed and self.model_calls != int(self.draft.hold_register is None)):
            raise ValueError("Invalid exception result")
        end = Decision(step="manual_review", reason="unverified")
        if self.draft:
            end = (Decision(step="needs_evidence", reason="missing_items") if self.draft.recommendation.missing
                   else Decision(step="draft", reason="review_ready"))
        if self.decisions != (Decision(step="exceptions", reason="policy_verified"), end):
            raise ValueError("Unexpected exception route")
        return self

    def check_against(self, policy: PolicyResult, register: HoldRegister | None = None) -> None:
        if (not policy.verified_against_sources or not policy.checklist
                or self.revision != policy.revision or self.extraction_id != policy.extraction_id
                or self.validation_id != policy.validation_id or self.replayed
                or register and not self.draft
                or self.draft and self.draft != ExceptionDraft.from_checklist(policy.checklist, register)):
            raise ValueError("Exception findings disagree with verified sources")
