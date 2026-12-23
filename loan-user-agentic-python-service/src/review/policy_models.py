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
                 owner: str, days: int | None) -> None:
    """Check both the proposed selection and the final, possibly partial, receipt."""
    expected = (("DOC-012", "1.0", "1", 2), ("DOC-012", "1.0", "2", 3))
    if days is not None:
        expected += (("SLA-009", "2.0", "1", 2), ("SLA-009", "2.0", "2", 3))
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


class Checklist(Contract):
    product: str
    product_page: int = Field(ge=1)
    owner: str
    items: tuple[ReceiptItem, ...] = Field(min_length=3, max_length=len(ITEMS))
    business_days: int | None = Field(gt=0, le=365)
    as_of: str
    clauses: tuple[Clause, ...]

    @model_validator(mode="after")
    def supported(self):
        cutoff = date.fromisoformat(self.as_of)
        for item in self.items:
            if ((item.page is None) != (item.received is None)
                    or item.received is not None and date.fromisoformat(item.received) > cutoff):
                raise ValueError("Unverified receipt")
        if all(i.received for i in self.items) != (self.business_days is not None):
            raise ValueError("Unexpected timing disclosure")
        verify_rules(self.clauses, self.product, [i.name for i in self.items], self.owner, self.business_days)
        return self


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
                    or checks[0].count != len(report.clauses)):
                raise ValueError("Incomplete policy support")
            end = (Decision(step="cite", reason="checklist_ready") if complete else
                   Decision(step="needs_evidence", reason="incomplete_checklist"))
        if self.decisions != (Decision(step="policy", reason="intake_validated"), end):
            raise ValueError("Unexpected policy route")
        return self
