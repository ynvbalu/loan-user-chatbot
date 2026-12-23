"""Public, revision-bound policy receipts. Only local citations may be displayed."""
import re
from datetime import date
from typing import Literal, get_args
from uuid import UUID

from pydantic import Field, model_validator

from .application_fields import FieldName
from .supervisor import Contract, Decision, ValidationSummary

ITEMS = [key[5:] for key in get_args(FieldName) if key.startswith("item:")]
DOCUMENT_HEADER = "Product Additional documents Review owner"
TIMING_HEADER = "Product Target Clock starts"


class PolicyRequest(Contract):
    revision: int = Field(ge=1)


def iso_day(value: str) -> str:
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected an ISO calendar date")
    return value


class Edition(Contract):
    document_id: Literal["DOC-012", "SLA-009"]
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+$")
    status: Literal["active", "archived"]
    effective_from: str
    effective_until: str | None
    review_due: str | None

    def require_coverage(self, day: str, as_of: str) -> None:
        start, end = iso_day(self.effective_from), self.effective_until
        if not start <= iso_day(day) <= iso_day(as_of) or end is not None and day >= iso_day(end):
            raise ValueError("Date outside edition")
        archived = end is not None and end <= as_of
        if archived != (self.status == "archived") or not archived and self.review_due is None:
            raise ValueError("Invalid edition status")
        if self.review_due is not None and (day if archived else as_of) >= iso_day(self.review_due):
            raise ValueError("Edition due for review")


class Clause(Contract):
    document_id: str
    version: str
    section: str
    page: int = Field(ge=1)
    heading: str
    quote: str = Field(min_length=12, max_length=900)


def table_rows(clause: Clause, header: str) -> dict[str, str]:
    _, table = clause.quote.split(header + "\n")
    rows = {}
    for line in table.splitlines():
        label, cells = line.split(" loan ", 1)
        product = label + " loan"
        if not label or not cells or product.casefold() in rows:
            raise ValueError("Ambiguous table")
        rows[product.casefold()] = line
    return rows


def verify_rules(clauses: tuple[Clause, ...], product: str, names: list[str],
                 owner: str, days: int | None, checklist: Edition, timing: Edition | None) -> None:
    """Check both the proposed selection and the final, possibly partial, receipt."""
    if (checklist.document_id != "DOC-012" or (days is None) != (timing is None)
            or timing and timing.document_id != "SLA-009"):
        raise ValueError("Mismatched editions")
    expected = (("DOC-012", checklist.version, "1", 2), ("DOC-012", checklist.version, "2", 3))
    if timing:
        # Only the original one-page SLA uses the compact layout.
        first, second = (1, 1) if timing.version == "1.0" else (2, 3)
        expected += (("SLA-009", timing.version, "1", first), ("SLA-009", timing.version, "2", second))
    if tuple((c.document_id, c.version, c.section, c.page) for c in clauses) != expected:
        raise ValueError("Unexpected policy citations")
    # Reconstruct complete cells, including every required document in order.
    common = f"Every file needs an {names[0]} and an {names[1]}."
    row = table_rows(clauses[0], DOCUMENT_HEADER).get(product.casefold())
    if (len(set(names)) != len(names) or not set(names) <= set(ITEMS)
            or not clauses[0].quote.casefold().startswith(common.casefold())
            or not re.fullmatch(r"[A-Za-z]+ desk", owner)
            or not row or row.casefold() != f"{product} {' and '.join(names[2:])} {owner}".casefold()
            or not row.endswith(" " + owner)
            or "request only the missing items" not in " ".join(clauses[1].quote.split())):
        raise ValueError("Unverified checklist")
    if days is not None:
        target = table_rows(clauses[2], TIMING_HEADER).get(product.casefold())
        if (target != f"{product} {days} business days Complete file received"
                or "A documented hold pauses the clock for each full business day on hold."
                not in " ".join(clauses[3].quote.split())):
            raise ValueError("Unverified timing rule")


class ReceiptItem(Contract):
    name: str
    received: str | None
    page: int | None = Field(ge=1)


def completion_date(items: tuple[ReceiptItem, ...], application_date: str) -> str | None:
    dates = [item.received for item in items if item.received is not None]
    if len(dates) != len(items):
        return None
    if max(dates) < application_date:
        raise ValueError("Check the application date")
    return max(dates)


class Checklist(Contract):
    product: str
    product_page: int = Field(ge=1)
    application_date: str
    application_page: int = Field(ge=1)
    checklist_edition: Edition
    complete_date: str | None
    timing_edition: Edition | None
    owner: str
    items: tuple[ReceiptItem, ...] = Field(min_length=3, max_length=len(ITEMS))
    business_days: int | None = Field(gt=0, le=365)
    as_of: str
    clauses: tuple[Clause, ...]

    @model_validator(mode="after")
    def supported(self):
        self.checklist_edition.require_coverage(self.application_date, self.as_of)
        for item in self.items:
            if ((item.page is None) != (item.received is None)
                    or item.received is not None and iso_day(item.received) > self.as_of):
                raise ValueError("Unverified receipt")
        latest = completion_date(self.items, self.application_date)
        if self.complete_date != latest or (latest is None) != (self.timing_edition is None):
            raise ValueError("Unexpected timing disclosure")
        if self.timing_edition and latest:
            self.timing_edition.require_coverage(latest, self.as_of)
        verify_rules(self.clauses, self.product, [i.name for i in self.items], self.owner,
                     self.business_days, self.checklist_edition, self.timing_edition)
        return self


class PolicyResult(PolicyRequest):
    extraction_id: UUID
    validation_id: UUID
    checklist: Checklist | None = Field(repr=False)
    issue: Literal["unsupported_product", "unavailable_rules", "no_checklist", "no_timing",
                   "uncertain_receipt", "unverified"] | None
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
                    or checks[0].count != len(report.clauses)):
                raise ValueError("Incomplete policy support")
            end = (Decision(step="cite", reason="checklist_ready") if complete else
                   Decision(step="needs_evidence", reason="incomplete_checklist"))
        if self.decisions != (Decision(step="policy", reason="intake_validated"), end):
            raise ValueError("Unexpected policy route")
        return self
