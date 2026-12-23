"""Validate the reviewed Riverglass inventory before opening any source."""

import json
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SectionId = Annotated[str, Field(pattern=r"^[1-9][0-9]*$")]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]


class IngestionError(Exception):
    """Safe to show on the command line. Never include source text or parser input."""


class OverlappingEditions(IngestionError):
    """A date can match more than one edition. The inventory cannot be used."""


class RelatedSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: Text
    section: SectionId


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(pattern=r"^[A-Z][A-Z0-9-]*-[0-9]+$")
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+$")
    title: Text
    department: Text
    language: Literal["en"]
    classification: Literal["public-training"]
    basis: Literal["demo", "fictional", "mixed"]
    effective_from: date
    effective_until: date | None
    status: Literal["active", "archived"]
    path: str = Field(pattern=r"^(guides|policies|historical)/[a-z0-9][a-z0-9._-]*\.(md|pdf)$")
    format: Literal["md", "pdf"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    sections: dict[SectionId, Text] = Field(min_length=1)
    pages: PositiveInt | None = None
    section_pages: dict[SectionId, PositiveInt] | None = None
    review_due: date | None = None
    approval_body: Text | None = None
    implementation_source: Text | None = None
    related: list[RelatedSection] = Field(default_factory=list)

    @field_validator("effective_from", "effective_until", "review_due", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if value is not None and (
            not isinstance(value, str) or date.fromisoformat(value).isoformat() != value
        ):
            raise ValueError("Use an ISO calendar date")
        return value

    def validate_revision(self, as_of: date) -> None:
        end = self.effective_until
        if self.effective_from > as_of or (end and end <= self.effective_from):
            raise IngestionError("Invalid effective interval")
        archived = end is not None and end <= as_of
        if archived != (self.status == "archived"):
            raise IngestionError("Revision status disagrees with the reference date")
        if self.review_due and self.review_due <= self.effective_from:
            raise IngestionError("Invalid review date")

        folder = "guides" if self.format == "md" else "policies"
        if archived:
            folder = "historical"
        if not self.path.startswith(folder + "/") or not self.path.endswith("." + self.format):
            raise IngestionError("Source path disagrees with status or format")
        if self.format == "pdf":
            mapping = self.section_pages or {}
            if not self.pages or mapping.keys() != self.sections.keys():
                raise IngestionError("Incomplete PDF page map")
            pages = [mapping[s] for s in sorted(mapping, key=int)]
            if pages != sorted(pages) or pages[-1] > self.pages:
                raise IngestionError("Invalid PDF page order or number")
        elif self.pages is not None or self.section_pages is not None:
            raise IngestionError("Markdown cannot declare PDF pages")


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    collection: Text
    as_of: date
    documents: list[Source] = Field(min_length=1)

    def validate_inventory(self) -> None:
        paths = set()
        revisions = set()
        previous: dict[str, Source] = {}
        for doc in sorted(self.documents, key=lambda d: d.effective_from):
            doc.validate_revision(self.as_of)
            key = (doc.document_id, doc.version)
            if key in revisions or doc.path in paths:
                raise IngestionError("Duplicate revision or source path")
            prior = previous.get(doc.document_id)
            if prior and (not prior.effective_until or prior.effective_until > doc.effective_from):
                raise OverlappingEditions("Overlapping policy revisions")
            paths.add(doc.path)
            revisions.add(key)
            previous[doc.document_id] = doc


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise IngestionError("Repeated JSON field in manifest")
        result[key] = value
    return result


def read_manifest(root: Path) -> Manifest:
    path = root / "manifest.json"
    try:
        if path.resolve() != path:
            raise IngestionError("Manifest must be a local file")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
        manifest = Manifest.model_validate(data)
    except (OSError, RuntimeError, ValueError) as exc:
        raise IngestionError("Missing or malformed knowledge manifest") from exc
    manifest.validate_inventory()
    return manifest
