"""A complete training register is separate from the model-readable application."""
from collections import Counter
from datetime import date, timedelta
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .application_fields import PageText
from .pdf_check import MAX_PAGES
from .supervisor import Contract


class Hold(Contract):
    reference: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Literal["Approved", "Pending", "Declined"]
    duration: Literal["Full day", "Half day"]
    reason: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9 ,.'-]{0,59}$")
    page: int = Field(ge=1, le=MAX_PAGES)

    @field_validator("day")
    @classmethod
    def valid_day(cls, value):
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError("Invalid hold date")
        return value


class HoldRegister(Contract):
    version: int = Field(ge=1)
    file_reference: str = Field(pattern=r"^[A-Za-z0-9_-]{2,40}$")
    entries: tuple[Hold, ...] = Field(max_length=100, repr=False)

    @model_validator(mode="after")
    def consistent(self):
        by_id = {}
        page = 0
        for row in self.entries:
            if not page <= row.page <= page + 1:
                raise ValueError("Missing or out-of-order register page")
            page = row.page
            details = (row.day, row.status, row.duration, row.reason)
            if by_id.setdefault(row.reference.casefold(), details) != details:
                raise ValueError("Conflicting entries for the same reference")
        return self

    def same_evidence(self, other: "HoldRegister") -> bool:
        # Pagination and row order are presentation. Retain repeated entries as evidence.
        def rows(register):
            return Counter((r.reference.casefold(), r.day, r.status, r.duration, r.reason) for r in register.entries)

        return self.file_reference == other.file_reference and rows(self) == rows(other)

    @classmethod
    def read(cls, pages: PageText, file_reference: str, version: int) -> "HoldRegister":
        # Reject the whole register if a page or row is missing or ambiguous.
        entries = []
        total = len(pages.texts)
        for number, text in enumerate(pages.texts, 1):
            lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
            header = f"Training hold register | {file_reference} | {number}/{total}"
            if len(lines) < 2 or lines[0] != header:
                raise ValueError("Check the register reference and pagination")
            if total == 1 and lines[1:] == ["No holds"]:
                break
            for line in lines[1:]:
                reference, day, status, duration, reason = (part.strip() for part in line.split("|"))
                entries.append(Hold(reference=reference, day=day, status=status, duration=duration,
                                    reason=reason, page=number))
        return cls(version=version, file_reference=file_reference, entries=tuple(entries))


def calendar(start: str, target: int, register: HoldRegister | None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Scan until the original target is met, including holds on newly reached dates."""
    entries = register.entries if register else ()
    holds = {row.day for row in entries if row.status == "Approved" and row.duration == "Full day"}
    day = date.fromisoformat(start)
    counted, excluded = [], []
    while len(counted) < target:
        day += timedelta(days=1)
        if day.weekday() < 5:
            key = day.isoformat()
            (excluded if key in holds else counted).append(key)
    return tuple(counted), tuple(excluded)
