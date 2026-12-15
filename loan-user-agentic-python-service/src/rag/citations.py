"""Validate claim references and resolve citations only from the supplied local passages."""

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .evidence import Selection


class _Sentence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    statement: str = Field(min_length=1, max_length=400)


class _Statement(_Sentence):
    source: str = Field(pattern=r"^E[1-5]$")


class Claim(_Statement):
    quote: str = Field(min_length=12, max_length=900)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    claims: list[Claim] = Field(max_length=5)


class LineClaim(_Statement):
    first_line: int = Field(ge=1)
    last_line: int = Field(ge=1)


class SelectedClaim(_Sentence):
    id: str = Field(pattern=r"^E[1-5]\.[1-9][0-9]*$")


class _Outcome(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    outcome: Literal["answer", "clarify", "insufficient"]


class LineDraft(_Outcome):
    claims: list[LineClaim] = Field(max_length=5)


class SelectedDraft(_Outcome):
    claims: list[SelectedClaim] = Field(max_length=5)


def numbered_lines(text: str) -> list[dict]:
    """Numbers belong to one passage and are never part of its quoted text."""
    return [{"line": i, "text": line} for i, line in enumerate(text.splitlines(), 1)]


def _excerpt(text: str, first: int, last: int) -> str | None:
    lines = text.splitlines(keepends=True)
    if not 1 <= first <= last <= len(lines):
        return None
    # Keep the original separators inside the excerpt, including CRLF and blank lines.
    return "".join(lines[first - 1:last]).strip()


def abstain(reason: str, *, detail: str | None = None) -> dict:
    return {
        "status": "insufficient_evidence",
        "reason": reason,
        **({"failure_detail": detail} if detail else {}),
        "answer": "I couldn't verify a complete answer from the available policy passages.",
        "citations": [],
    }


def _unique_fields(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate response field")
    return result


def _normalized(text: str) -> str:
    return " ".join(text.split())


# Only the application may add citation labels and source locations.
_INLINE_REFERENCE = re.compile(
    r"[\[\]<>]|https?://|\bE\d+\b|\b[A-Z]+(?:-[A-Z]+)*-\d+\b|"
    r"\b(?:page|section|version|v)\s*\d|§", re.IGNORECASE
)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*%?")
_LOCATION = re.compile(
    r"where (?:is|can i find) (?:the )?(.+?) in ([a-z]+(?:-[a-z]+)*-\d+)\??", re.IGNORECASE
)


def _citation(passage: dict, source: str, index: int, quote: str, field: str = "text") -> dict:
    return {
        "reference": index, "source": source, "quote": quote, "quote_field": field,
        **{key: passage[key] for key in (
            "document_id", "title", "version", "section", "heading", "page", "path", "chunk_id",
        )},
    }


def passage_quote(passage: dict, source: str, quote: str) -> dict:
    """Display an exact local excerpt as evidence, without a model paraphrase."""
    if not 12 <= len(quote) <= 900 or quote not in passage["text"]:
        return abstain("invalid_citation", detail="quote_mismatch")
    return {
        "status": "answered", "method": "passage_quote",
        "answer": f'{passage["heading"]} [1]\n{quote}',
        "citations": [_citation(passage, source, 1, quote)],
    }


def locate(question: str, evidence: dict[str, dict]) -> dict | None:
    """Resolve a named heading from verified metadata without asking chat to infer a page."""
    match = _LOCATION.fullmatch(_normalized(question))
    if not match:
        return None
    topic, document = match.groups()
    matches = {}
    for label, hit in evidence.items():
        heading = _normalized(hit["heading"]).casefold()
        if (hit["document_id"] == document.upper()
                and topic.casefold() in {heading, f"{heading} rule", f"{heading} section"}):
            matches.setdefault((hit["version"], hit["section"], hit["page"]), (label, hit))
    if len(matches) != 1:
        return None
    label, hit = next(iter(matches.values()))
    page = f', page {hit["page"]}' if hit["page"] is not None else ""
    return {
        "status": "answered", "method": "location",
        "answer": (f'See {hit["title"]} ({hit["document_id"]} v{hit["version"]}), '
                   f'section {hit["section"]}, {hit["heading"]}{page}. [1]'),
        "citations": [_citation(hit, label, 1, hit["heading"], "heading")],
    }


_CONTACT = re.compile(
    r"(?:which|what) (desk|team|unit|office) (handles|handled|receives|received) "
    r"([a-z][a-z -]{0,70})[?.]?", re.IGNORECASE,
)
_ROUTE = re.compile(
    r"(?:For this fictional exercise, )?(?:route|send|direct|forward) "
    r"([a-z][a-z -]{0,70}) to (desk|team|unit|office) [a-z0-9-]{1,24}\.(?= |$)",
    re.IGNORECASE,
)


def routing_lookup(question: str, evidence: dict[str, dict]) -> tuple[str, dict | None]:
    """Use a unique heading to clarify a contact lookup and retain its direct quote."""
    match = _CONTACT.fullmatch(_normalized(question))
    if not match:
        return question, None
    role, verb, topic = match.groups()
    headings = {topic.casefold(), f"{topic.casefold()} questions"}
    matches = [(key, row) for key, row in evidence.items()
               if _normalized(row["heading"]).casefold() in headings]
    if len(matches) != 1:
        return question, None
    label, hit = matches[0]
    text = _normalized(hit["text"])
    route = _ROUTE.match(text)
    if (not route or route[1].casefold() != _normalized(hit["heading"]).casefold()
            or route[2].casefold() != role.casefold()
            or re.search(r"\b(?:except|unless|instead|however|only if|otherwise)\b", text, re.IGNORECASE)
            or len(re.findall(rf"\b(?i:{role}) [A-Z0-9][\w-]*\b", text)) != 1):
        return question, None
    # The topic is restricted to the requested words plus an optional "questions".
    # Keep the recipient out of the question and leave date selection to the caller.
    present = "receives" if verb.lower().startswith("receiv") else "handles"
    clarified = f"Which {role.lower()} {present} {route[1].lower()}?"
    quote = route[0]
    return clarified, {
        "status": "answered", "method": "routing_quote", "answer": f"{quote} [1]",
        "citations": [_citation(hit, label, 1, quote)],
    }


def resolve(content: str, evidence: dict[str, dict], *, use_lines: bool = False,
            contexts: dict[str, dict[int, tuple[int, int]]] | None = None,
            selections: dict[str, Selection] | None = None) -> dict:
    """Reject the entire answer if even one claim lacks verifiable provenance."""
    if not isinstance(content, str) or len(content) > 16000:
        return abstain("invalid_response")
    try:
        schema = SelectedDraft if selections is not None else LineDraft if use_lines else Draft
        draft = schema.model_validate(json.loads(content, object_pairs_hook=_unique_fields))
    except (ValueError, RecursionError):
        return abstain("invalid_response")
    if isinstance(draft, _Outcome):
        if (draft.outcome == "answer") != bool(draft.claims):
            return abstain("invalid_response")
        if draft.outcome == "clarify":
            return abstain("ambiguous_question")
        if draft.outcome == "insufficient":
            return abstain("missing_support", detail="insufficient_evidence")
    if not draft.claims:
        return abstain("missing_support", detail="empty_claims")

    sentences = []
    citations = []
    for index, claim in enumerate(draft.claims, start=1):
        if isinstance(claim, SelectedClaim):
            selection = selections.get(claim.id)
            if selection is None:
                return abstain("invalid_citation", detail="unknown_selection")
            source = selection.source
        else:
            source = claim.source
        passage = evidence.get(source)
        statement = _normalized(claim.statement)
        # Only report fixed codes. Never return an unverified claim or provider text.
        if passage is None:
            return abstain("invalid_citation", detail="unknown_source")
        if _INLINE_REFERENCE.search(statement):
            return abstain("invalid_citation", detail="inline_reference")
        if isinstance(claim, SelectedClaim):
            support = selection.support
            quote = _excerpt(passage["text"], *selection.span)
        elif isinstance(claim, LineClaim):
            support = _excerpt(passage["text"], claim.first_line, claim.last_line)
            if not support:
                return abstain("invalid_citation", detail="invalid_line_range")
            quote = support
            if contexts is not None:
                # Only a single block or data row can support a claim. A header, divider
                # or adjacent row can appear in the displayed quote but cannot supply numbers.
                spans = contexts.get(claim.source, {})
                span = spans.get(claim.first_line)
                if span is None or span != spans.get(claim.last_line):
                    return abstain("invalid_citation", detail="invalid_line_range")
                quote = _excerpt(passage["text"], *span)
        else:
            support = quote = _normalized(claim.quote)
            if len(quote) < 12 or quote not in _normalized(passage["text"]):
                return abstain("invalid_citation", detail="quote_mismatch")
        if quote is None or len(quote) > 900 or len(_normalized(quote)) < 12:
            return abstain("invalid_citation", detail="invalid_line_range")
        if not set(_NUMBER.findall(statement)) <= set(_NUMBER.findall(support)):
            return abstain("invalid_citation", detail="unsupported_number")
        sentences.append(f"{statement} [{index}]")
        citations.append(_citation(passage, source, index, quote))
    return {"status": "answered", "method": "generated", "answer": " ".join(sentences), "citations": citations}
