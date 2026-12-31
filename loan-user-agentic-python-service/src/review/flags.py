"""Reconcile fictional review records locally. No borrower scoring or assignment."""
import re
from collections import Counter, defaultdict
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from src.rag.manifest import IngestionError
from src.rag.revisions import digest

from .application_fields import PageText
from .pdf_check import MAX_PAGES
from .policy_models import Clause, Edition, iso_day
from .policy_retrieval import retrieve
from .referral import Referral, ReferralIssue, Tier
from .supervisor import Contract

# Reviewed RISK-008 v1.0 edition metadata and exact clauses, including page numbers.
# A new or changed rule needs explicit review before the local mapping can use it.
REVIEWED_RULES = "8749a18442e26f196eca11a19dbd1b393e032139829c9b0133d6cf473ed4a0a6"
MAX_REPORTS = 10


class UnverifiedFlagPolicy(ValueError):
    """Timing and intake are independent of an unavailable flag rule."""


Issue = Literal["critical_missing", "critical_conflict", "count_missing", "count_conflict",
                "status_conflict", "closure_unverified", "count_mismatch"]


class FlagRow(Contract):
    page: int = Field(ge=1, le=MAX_PAGES)
    key: str
    value: str
    closed: str | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.key == "Critical":
            valid = self.value in ("Yes", "No", "Unknown")
        elif self.key == "Open count":
            valid = self.value == "Unknown" or re.fullmatch(r"(?:0|[1-9][0-9]?|100)", self.value)
        else:
            valid = (self.key.lower() != "critical" and re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,31}", self.key)
                     and self.value in ("Open", "Closed"))
        if not valid or self.closed is not None and self.value != "Closed":
            raise ValueError("Invalid report row")
        if self.closed is not None:
            iso_day(self.closed)
        return self


class FlagReport(Contract):
    file_reference: str = Field(pattern=r"^[A-Za-z0-9_-]{2,40}$")
    assessed: str
    page_count: int = Field(ge=1, le=MAX_PAGES)
    rows: tuple[FlagRow, ...] = Field(min_length=1, max_length=100, repr=False)

    @property
    def urgent(self) -> bool:
        return any(row.key == "Critical" and row.value == "Yes" for row in self.rows)

    @model_validator(mode="after")
    def valid(self):
        iso_day(self.assessed)
        page = 0
        for row in self.rows:
            if not page <= row.page <= page + 1:
                raise ValueError("Missing or out-of-order flag page")
            page = row.page
        if page != self.page_count:
            raise ValueError("Incomplete flag report")
        return self

    def same_evidence(self, other: "FlagReport") -> bool:
        def entries(report):
            return Counter((r.key, r.value, r.closed) for r in report.rows)

        return (self.file_reference == other.file_reference and self.assessed == other.assessed
                and entries(self) == entries(other))

    @classmethod
    def read(cls, pages: PageText, reference: str) -> "FlagReport":
        rows = []
        assessed = None
        for page, text in enumerate(pages.texts, 1):
            lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
            if len(lines) < 2:
                raise ValueError("Missing report evidence")
            title, file, day, position = (cell.strip() for cell in lines[0].split("|"))
            if (title != "Training flag report" or file != reference or position != f"{page}/{len(pages.texts)}"
                    or assessed is not None and assessed != day):
                raise ValueError("Mismatched report page")
            assessed = day
            for line in lines[1:]:
                key, value, *dates = (cell.strip() for cell in line.split("|"))
                if len(dates) > 1 or len(rows) >= 100:
                    raise ValueError("Invalid row or report too long")
                if key not in ("Critical", "Open count"):
                    if not key.isascii():
                        raise ValueError("Invalid flag identifier")
                    key = key.upper()
                rows.append(FlagRow(page=page, key=key, value=value, closed=dates[0] if dates else None))
        return cls(file_reference=reference, assessed=assessed, page_count=len(pages.texts), rows=tuple(rows))


class Assessment(Contract):
    report: FlagReport
    urgent: bool
    problems: tuple[Issue, ...]
    open_ids: tuple[str, ...]
    closed_ids: tuple[str, ...]
    disputed_ids: tuple[str, ...]
    tier: Tier | None


def reconcile(report: FlagReport) -> Assessment:
    critical = {row.value for row in report.rows if row.key == "Critical"}
    counts = {row.value for row in report.rows if row.key == "Open count"}
    problems = []
    urgent = report.urgent
    if not critical or "Unknown" in critical:
        problems.append("critical_missing")
    if {"Yes", "No"} <= critical:
        problems.append("critical_conflict")
    if not counts or "Unknown" in counts:
        problems.append("count_missing")
    if len(counts - {"Unknown"}) > 1:
        problems.append("count_conflict")

    groups = defaultdict(set)
    for row in report.rows:
        if row.key not in ("Critical", "Open count"):
            groups[row.key].add((row.value, row.closed))
    opened, closed, disputed = [], [], []
    for key, evidence in sorted(groups.items()):
        if len(evidence) != 1:
            disputed.append(key)
            problems.append("status_conflict")
            continue
        status, day = next(iter(evidence))
        if status == "Open":
            opened.append(key)
        elif day and day < report.assessed:
            closed.append(key)
        else:
            disputed.append(key)
            problems.append("closure_unverified")
    if not disputed and len(counts) == 1 and "Unknown" not in counts and counts != {str(len(opened))}:
        problems.append("count_mismatch")

    tier = None
    if not problems:
        tier = "High" if urgent or len(opened) >= 2 else "Elevated" if opened else "Standard"
    return Assessment(report=report, urgent=urgent, problems=tuple(dict.fromkeys(problems)),
                      open_ids=tuple(opened), closed_ids=tuple(closed), disputed_ids=tuple(disputed), tier=tier)


class FlagResult(Contract):
    extraction_id: UUID
    validation_id: UUID
    revision: int
    hold_version: int
    version: int
    assessments: tuple[Assessment, ...] = Field(min_length=1, max_length=MAX_REPORTS, repr=False)
    referral: Referral | ReferralIssue
    edition: Edition
    clauses: tuple[Clause, ...]
    model_calls: Literal[0] = 0
    replayed: bool
    transfer_cancelled: bool


def validated_reports(reports: tuple[FlagReport, ...], reference: str, start: str, cutoff: str):
    """Recheck the source records independently of the policy used to assign a tier."""
    if not reports or len(reports) > MAX_REPORTS:
        raise ValueError("Invalid assessment history")
    checked = tuple(FlagReport.model_validate(entry) for entry in reports)
    for report in checked:
        if report.file_reference != reference or not start <= report.assessed <= cutoff:
            raise ValueError("Mismatched flag evidence")
        start = report.assessed
    return checked


def assess_history(snapshot: dict, reports: tuple[FlagReport, ...], reference: str, start: str):
    assessments = []
    for report in validated_reports(reports, reference, start, snapshot["as_of"]):
        try:
            edition, clauses = retrieve(snapshot, "RISK-008", report.assessed, sections=("1", "2", "5", "6"))
        except (ValueError, IngestionError, KeyError, TypeError, AttributeError) as exc:
            raise UnverifiedFlagPolicy from exc
        if digest([edition.model_dump(), *[c.model_dump() for c in clauses]]) != REVIEWED_RULES:
            raise UnverifiedFlagPolicy("Unreviewed exception policy")
        assessments.append(reconcile(report))
    return tuple(assessments), edition, clauses
