"""Private contracts for a single review of a pinned public edition."""

from typing import Literal

from pydantic import Field, field_validator, model_validator

from src.core import financial_chat
from src.core.models import FinancialSource
from src.rag.financial import CATALOG
from src.rag.financial_index import FINANCIAL
from src.rag.mistral_embeddings import MAX_INPUT_BYTES

from .supervisor import Assignment, Contract


class Question(Contract):
    source: FinancialSource
    text: str = Field(min_length=1, max_length=4000, repr=False)

    @field_validator("text")
    @classmethod
    def within_budget(cls, text: str) -> str:
        if not text.strip() or len(text.encode()) > MAX_INPUT_BYTES:
            raise ValueError("Invalid public question")
        return text


class RetrievalInput(Contract):
    task: Assignment
    question: Question

    @field_validator("task")
    @classmethod
    def retrieval_only(cls, task: Assignment) -> Assignment:
        if task.worker != "retrieve" or task.attempt != 1:
            raise ValueError("Unexpected retrieval assignment")
        return task


class Reference(Contract):
    source_id: str
    authority: FinancialSource
    edition: str
    historical: bool
    anchor: str
    page: int | None = None
    title: str | None = None
    heading: str | None = None
    parent_anchors: tuple[str, ...]
    chunk_id: str | None = Field(default=None, min_length=1)
    classification: Literal["financial-reference"] | None = None
    issuer: Literal["CFPB", "VA"] | None = None
    start: int | None = Field(default=None, ge=0)
    requires_lead_in: bool = False
    ambiguous_lead_in: bool = False
    url: str | None = None

    @field_validator("parent_anchors", mode="before")
    @classmethod
    def freeze_anchors(cls, anchors):
        return tuple(anchors) if isinstance(anchors, list) else anchors


class Passage(Contract):
    citation: Reference
    text: str = Field(min_length=1, max_length=4096, repr=False)
    rank: int | None = Field(default=None, ge=1, le=5)
    dense_rank: int | None = Field(default=None, ge=1)
    score: float | None = Field(default=None, ge=-1.00001, le=1.00001, allow_inf_nan=False)


class RetrievalOutput(Contract):
    task: Assignment
    source: FinancialSource
    candidates: tuple[Passage, ...] = Field(max_length=5)
    prompt_tokens: int | None = Field(default=None, ge=0)

    def passages(self) -> list[dict]:
        # Give the existing classifier a disposable copy, never the shared snapshot.
        return [hit.model_dump(mode="json", exclude_none=True, exclude_unset=True) for hit in self.candidates]

    @model_validator(mode="after")
    def scoped(self):
        if self.task.worker != "retrieve" or self.task.attempt != 1:
            raise ValueError("Unexpected retrieval assignment")
        if not financial_chat.valid_review_passages(self.passages(), self.source):
            raise ValueError("Invalid public passage")
        seen_ids = set()
        seen_passages = set()
        for position, hit in enumerate(self.candidates, 1):
            ref = hit.citation
            issuer = "VA" if self.source == "historical_manual" else "CFPB"
            if ref.issuer not in (None, issuer) or hit.rank not in (None, position):
                raise ValueError("Inconsistent ranking")
            # Different chunks can share a page and section, but the same extract
            # must never be counted twice just because its ID changed.
            key = (ref.source_id, ref.anchor, ref.page, hit.text)
            if key in seen_passages or (ref.chunk_id is not None and ref.chunk_id in seen_ids):
                raise ValueError("Duplicate public passage")
            seen_passages.add(key)
            if ref.chunk_id is not None:
                seen_ids.add(ref.chunk_id)
        return self

    @classmethod
    def from_report(cls, request: RetrievalInput, report: dict) -> "RetrievalOutput":
        source = request.question.source
        issuer = "VA" if source == "historical_manual" else "CFPB"
        allowed = {"collection", "issuer", "authority", "source_id", "edition", "eligible",
                   "status", "candidates", "prompt_tokens"}
        if (not isinstance(report, dict) or report.keys() - allowed
                or report.get("collection", FINANCIAL.name) != FINANCIAL.name
                or report.get("authority", source) != source or report.get("issuer", issuer) != issuer
                or not isinstance(report.get("candidates"), list)
                or report.get("status", "candidates") not in ("candidates", "empty_scope")
                or (report.get("status") == "empty_scope" and report["candidates"])):
            raise ValueError("Invalid retrieval report")
        if "eligible" in report:
            eligible = report["eligible"]
            if (type(eligible) is not int or eligible < len(report["candidates"])
                    or ("status" in report and (report["status"] == "empty_scope") != (eligible == 0))):
                raise ValueError("Inconsistent eligible count")
        # Even an empty result must refer to a known edition of the selected source.
        if not any(doc.issuer == issuer and report.get("source_id") in (None, doc.identifier)
                   and report.get("edition") in (None, doc.edition) for doc in CATALOG):
            raise ValueError("Unexpected source filter")
        result = cls(task=request.task, source=source, candidates=tuple(report["candidates"]),
                     prompt_tokens=report.get("prompt_tokens"))
        if any(report.get("source_id") not in (None, hit.citation.source_id)
               or report.get("edition") not in (None, hit.citation.edition) for hit in result.candidates):
            raise ValueError("Unexpected source filter")
        return result


class AssessmentInput(Contract):
    task: Assignment
    question: Question
    evidence: RetrievalOutput

    @model_validator(mode="after")
    def bound(self):
        earlier = self.evidence.task
        if (self.task.worker != "assess" or self.task.attempt != 1 or not self.evidence.candidates
                or self.evidence.source != self.question.source or earlier.case_id != self.task.case_id
                or earlier.revision != self.task.revision):
            raise ValueError("Evidence does not belong to this assessment")
        return self


class AssessmentOutput(Contract):
    task: Assignment
    decision: Literal["supported", "abstain"]
    chosen: tuple[int, ...] = Field(max_length=5)

    @model_validator(mode="after")
    def consistent(self):
        if (self.task.worker != "assess" or self.task.attempt != 1
                or bool(self.chosen) != (self.decision == "supported")
                or len(set(self.chosen)) != len(self.chosen) or any(i < 0 for i in self.chosen)):
            raise ValueError("Inconsistent assessment")
        return self
