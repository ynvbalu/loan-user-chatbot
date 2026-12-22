"""Local reviewer answers on top of an immutable, verified extraction."""
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from .application_fields import ApplicationField, ExtractionResult, FieldName, normalize_value
from .supervisor import Contract


class Change(Contract):
    revision: int = Field(ge=1)
    key: FieldName
    action: Literal["select", "enter", "reopen"]
    evidence_index: int | None = Field(default=None, ge=0)
    value: str | None = Field(default=None, min_length=1, max_length=96, repr=False)


class Answer(Contract):
    key: FieldName
    value: str = Field(min_length=1, max_length=96, repr=False)
    evidence_index: int | None
    page: int | None


class IntakeCheck(Contract):
    """Partition the current fields with Clarifications.remaining, without copying PDF text."""
    status: Literal["needs_clarification", "needs_evidence", "ready_for_policy"]
    cited: tuple[FieldName, ...]
    needs_evidence: tuple[FieldName, ...]


class Clarifications(Contract):
    extraction_id: UUID
    validation_id: UUID
    revision: int
    answers: tuple[Answer, ...] = Field(repr=False)
    remaining: tuple[FieldName, ...]
    intake: IntakeCheck
    model_calls: Literal[0] = 0
    transfer_cancelled: bool = False


class StaleRevision(Exception):
    pass


class CurrencyMismatch(ValueError):
    pass


def _check_currency(source: ExtractionResult, answers: tuple[Answer, ...]) -> None:
    fields = {f.key: f for f in source.fields}
    saved = {a.key: a for a in answers}
    if "currency" in saved:
        code = saved["currency"].value
    elif fields["currency"].status == "supported":
        code = fields["currency"].evidence[0].value
    else:
        return

    amount = fields["amount"]
    if "amount" in saved:
        index = saved["amount"].evidence_index
        # A manual amount has no source unit. A cited one keeps its own unit.
        units = {amount.evidence[index].amount_currency} if index is not None else set()
    elif amount.status == "supported":
        units = {p.amount_currency for p in amount.evidence}
    else:
        return
    units.discard(None)
    if units and code not in units:
        raise CurrencyMismatch


def _answer(field: ApplicationField, change: Change) -> Answer:
    index = change.evidence_index
    if field.status == "conflict":
        if (change.action != "select" or change.value is not None or index is None
                or index >= len(field.evidence)):
            raise ValueError("Choose a cited value")
        proof = field.evidence[index]
        return Answer(key=field.key, value=proof.value, evidence_index=index, page=proof.page)
    if (field.status not in ("missing", "verify") or change.action != "enter"
            or index is not None or change.value is None):
        raise ValueError("Expected a reviewer entry")
    raw = change.value.strip()
    if not raw.isprintable() or not raw:
        raise ValueError("Invalid reviewer entry")
    # Currency has its own question. Never silently strip a unit from a typed amount.
    if field.key in ("amount", "asset_cost", "cash_flow") and any(c not in "0123456789., " for c in raw):
        raise ValueError("Enter the number only")
    value = normalize_value(field.key, raw)[field.key]
    return Answer(key=field.key, value=value, evidence_index=None, page=None)


def _validate_intake(source: ExtractionResult, answers: tuple[Answer, ...],
                     remaining: tuple[FieldName, ...]) -> IntakeCheck:
    # Only the immutable extraction and this revision's saved choices are authoritative.
    saved = {answer.key: answer for answer in answers}
    cited, gaps = [], []
    for field in source.fields:
        if field.key in remaining:
            continue
        answer = saved.get(field.key)
        if answer:
            index = answer.evidence_index
            if index is None:
                gaps.append(field.key)
                continue
            if not 0 <= index < len(field.evidence):
                raise ValueError("Invalid intake selection")
            proof = field.evidence[index]
            if field.status != "conflict" or (answer.page, answer.value) != (proof.page, proof.value):
                raise ValueError("Mismatched intake selection")
        elif field.status != "supported" or not field.evidence:
            raise ValueError("Missing intake evidence")
        # Choosing between verified quotes cannot resolve a separate unreadable value.
        (gaps if field.invalid_pages else cited).append(field.key)
    status = "needs_clarification" if remaining else "needs_evidence" if gaps else "ready_for_policy"
    return IntakeCheck(status=status, cited=tuple(cited), needs_evidence=tuple(gaps))


@dataclass(frozen=True)
class ClarificationState:
    revision: int = 1
    answers: tuple[Answer, ...] = ()
    last_change: bytes | None = None

    def view(self, source: ExtractionResult, *, cancelled: bool = False) -> Clarifications:
        done = {a.key for a in self.answers}
        remaining = tuple(f.key for status in ("conflict", "verify", "missing")
                          for f in source.fields if f.status == status and f.key not in done)
        return Clarifications(extraction_id=source.request_id, validation_id=source.validation_id,
                              revision=self.revision, answers=self.answers, remaining=remaining,
                              intake=_validate_intake(source, self.answers, remaining),
                              transfer_cancelled=cancelled)

    def apply(self, source: ExtractionResult, change: Change) -> "ClarificationState":
        digest = sha256(change.model_dump_json().encode()).digest()
        if digest == self.last_change:
            return self
        if change.revision != self.revision:
            raise StaleRevision
        field = next((f for f in source.fields if f.key == change.key), None)
        if field is None or field.status == "supported":
            raise ValueError("No question for this field")
        kept = tuple(a for a in self.answers if a.key != field.key)
        if change.action == "reopen":
            if len(kept) == len(self.answers) or change.value is not None or change.evidence_index is not None:
                raise ValueError("No answer to reopen")
        else:
            answer = _answer(field, change)
            if answer in self.answers:
                return self
            kept += (answer,)
            if answer.key in ("currency", "amount"):
                _check_currency(source, kept)
        return ClarificationState(self.revision + 1, kept, digest)
