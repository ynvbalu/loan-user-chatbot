"""Validate claim references and resolve citations only from the supplied local passages."""

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .evidence import Ceiling, Selection, roles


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
_QUANTITY = re.compile(
    r"(?<![\w.])(\d+(?:[.,]\d+)*)\s+(?:(active|business|calendar)\s+)?"
    r"(second|minute|hour|day|week|month|year|loan|file|assignment)s?\b", re.I,
)
_NEGATIVE = re.compile(
    r"\b(?:not|never|cannot|no|without|prohibited|forbidden|disallowed|excluded|ineligible)\b|n['’]t\b"
)
_OPPOSITES = (
    (r"mortgage rate|interest rate", r"apr|annual percentage rate"),
    (r"source|original owner|current owner", r"destination|recipient|new owner"),
    (r"only if|only when|provided that|as long as", r"unless|except when|except if"),
    (r"out of (?:the )?office|away|absent", r"in (?:the )?office|on duty|present"),
    (r"before|prior to", r"after|following"),
    (r"required|mandatory|must", r"optional|voluntary"),
    (r"includ(?:e[ds]?|ing)|counts? toward", r"exclud(?:e[ds]?|ing)|ignored"),
    (r"at most|maximum|up to", r"at least|minimum|more than"),
    (r"less than|under|below", r"greater than|above|exceeds?"),
)
_ACTION = re.compile(
    r"\b(?:i|we|the (?:bot|assistant))(?:['’]ve)? (?:have |already |successfully )*"
    r"(?:transferred|moved|approved|assigned|reassigned|executed|checked|verified|completed|performed)\b|"
    r"\b(?:transfer|handoff|reassignment|loans?|ownership) (?:has |have |was |were |is |been |successfully )*"
    r"(?:complete|completed|approved|executed|transferred|reassigned|moved|successful|succeeded|occurred|done|"
    r"took place|went through)\b", re.I,
)
_QUALIFIER = re.compile(r"\b(?:if|only when|unless|except|provided that|as long as)\b", re.I)


def _cuts_context(quote: str, passage: str) -> bool:
    """An exact fragment can still trim a negation, exception or digit."""
    before, _, after = _normalized(passage).partition(_normalized(quote))
    if (quote[0].isdigit() and re.search(r"(?:\d[.,]?|[−-])$", before)
            or quote[-1].isdigit() and re.match(r"(?:[.,]?\d|%)", after)):
        return True
    prefix = re.split(r"(?<=[.!?])\s+", before)[-1].casefold()
    suffix = "" if quote.endswith((".", "!", "?")) else re.split(r"(?<=[.!?])\s+", after)[0]
    return bool(_NEGATIVE.search(prefix) or _QUALIFIER.search(prefix) or _QUALIFIER.search(suffix))


def _claim_error(statement: str, support: str) -> str | None:
    """Veto common reversals even when all the numbers and the quote are genuine."""
    if _ACTION.search(statement):
        return "action_claim"
    claim = statement.casefold().replace("no more than", "at most")
    text = _normalized(support).casefold().replace("no more than", "at most")
    negative_number = r"(?:^|[\s(])[−-](\d+(?:[.,]\d+)*%?)"
    signed_claims = set(re.findall(negative_number, claim))
    signed_evidence = set(re.findall(negative_number, text))
    if signed_claims != signed_evidence.intersection(_NUMBER.findall(claim)):
        return "unsupported_number"
    for number, modifier, unit in _QUANTITY.findall(claim):
        uses = [(m, u) for n, m, u in _QUANTITY.findall(text) if n == number]
        # "Active" can be supplied by a workload table's column header.
        # Business and calendar days, however, cannot be interchanged or inferred.
        if uses and (modifier, unit) not in uses and not (
                unit in ("loan", "file", "assignment") and any(
                    u == unit and {m, modifier} == {"", "active"} for m, u in uses)):
            return "unsupported_unit"
    # Match the closest sentence rather than borrowing a negation elsewhere in a paragraph.
    words = set(re.findall(r"\w+", claim))
    clauses = re.split(r"(?<=[.!?])\s+", text)
    clause = max(clauses, key=lambda s: len(words.intersection(re.findall(r"\w+", s))))
    if bool(_NEGATIVE.search(claim)) != bool(_NEGATIVE.search(clause)):
        return "reversed_condition"
    if "without" in claim and "without" in clause:
        if bool(_NEGATIVE.search(claim.replace("without", ""))) != bool(
                _NEGATIVE.search(clause.replace("without", ""))):
            return "reversed_condition"
    if (re.search(r"\b(?:must|requires?|only if|mandatory)\b", clause)
            and re.search(r"\b(?:need not|can skip|may skip|not required|unnecessary|even if)\b", claim)):
        return "reversed_condition"
    for left, right in _OPPOSITES:
        a, b = (rf"\b(?:{side})\b" for side in (left, right))
        if ((re.search(a, clause) and re.search(b, claim) and not re.search(b, clause))
                or (re.search(b, clause) and re.search(a, claim) and not re.search(a, clause))):
            return "reversed_condition"
    if _QUALIFIER.search(clause) and re.search(
            r"\b(?:can|may|allow\w*|permit\w*|always|eligible)\b", claim) and not re.search(
            r"\b(?:if|unless|except|requires?|must|when|provided|as long as)\b", claim):
        return "missing_condition"
    return None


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


def _verify_ceiling(claims: list, citations: list[dict], evidence: dict, rule: Ceiling,
                    conditions: list[tuple[str, str]], selections: dict[str, Selection] | None) -> dict:
    """A valid draft must actually cite the applicable rule. Never repair a bad draft."""
    def cites_limit(claim, ref):
        if ref["source"] != rule.source or rule.value not in _NUMBER.findall(claim.statement):
            return False
        if rule.table and isinstance(claim, SelectedClaim):
            # The display quote also contains neighboring rows and examples.
            # Only the selected maximum field in the matched row is evidence.
            column = rule.table["headers"][rule.table["value_column"]]
            return (selections is not None and selections[claim.id].column == column
                    and ref["quote"] == rule.quote)
        return rule.value in _NUMBER.findall(ref["quote"]) and rule.role in roles(ref["quote"])

    pairs = list(zip(claims, citations, strict=True))
    if not any(cites_limit(claim, ref) for claim, ref in pairs):
        return abstain("missing_support", detail="uncited_limit")
    # Render the verified value from its own row. Do not use neighboring figures,
    # example assignments or a generated paraphrase of a qualifying condition.
    for draft, ref in pairs:
        claim = _normalized(draft.statement)
        if any(_normalized(ref["quote"]) == _normalized(note) for note in rule.notes):
            continue
        if ref["source"] == rule.source and _NUMBER.search(claim) and (
                set(_NUMBER.findall(claim)) != {rule.value} or roles(claim) - {rule.role}
                or any(unit + "s" != rule.unit for _, _, unit in _QUANTITY.findall(claim.lower()))):
            return abstain("invalid_citation", detail="wrong_limit")
    quotes = [(rule.source, rule.quote), *conditions]
    if any(_ACTION.search(_normalized(quote)) or _INLINE_REFERENCE.search(_normalized(quote))
           for _, quote in conditions):
        return abstain("invalid_citation", detail="unsafe_condition")
    if len(quotes) > 5 or any(key not in evidence or not 12 <= len(quote) <= 900 or
                              quote not in evidence[key]["text"] for key, quote in quotes):
        return abstain("missing_support", detail="incomplete_conditions")
    article = "an" if rule.role.startswith("o") else "a"
    unit = rule.unit.removesuffix("s") if rule.value == "1" else rule.unit
    lines = [f"The maximum workload for {article} {rule.role} is {rule.value} active {unit}. [1]"]
    lines.extend(f"{_normalized(quote)} [{i}]" for i, (_, quote) in enumerate(conditions, 2))
    references = [
        _citation(evidence[key], key, i, quote) for i, (key, quote) in enumerate(quotes, 1)
    ]
    if rule.table:
        references[0]["table"] = rule.table
    return {"status": "answered", "method": "generated", "answer": "\n".join(lines), "citations": references}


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
            selections: dict[str, Selection] | None = None, rule: Ceiling | None = None,
            conditions: list[tuple[str, str]] | None = None,
            rate: tuple[str, set[tuple[str, str]]] | None = None) -> dict:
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
    rate_cited = False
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
        if not isinstance(claim, SelectedClaim) and _cuts_context(support, passage["text"]):
            return abstain("invalid_citation", detail="incomplete_quote")
        if not set(_NUMBER.findall(statement)) <= set(_NUMBER.findall(support)):
            return abstain("invalid_citation", detail="unsupported_number")
        error = _claim_error(statement, support)
        if error:
            return abstain("invalid_citation", detail=error)
        if rate and "%" in statement:
            # Validate the selected text, not the surrounding passage or an
            # expanded table quotation that could include an unrelated fee.
            value, sources = rate
            values = set(re.findall(r"\d+(?:\.\d+)?%", statement))
            if values != {value} or not any(label == source and sentence in _normalized(support)
                                            for label, sentence in sources):
                return abstain("missing_rate")
            rate_cited = True
        sentences.append(f"{statement} [{index}]")
        citations.append(_citation(passage, source, index, quote))
    if rate and not rate_cited:
        return abstain("missing_rate")
    if rule:
        return _verify_ceiling(draft.claims, citations, evidence, rule, conditions or [], selections)
    return {"status": "answered", "method": "generated", "answer": " ".join(sentences), "citations": citations}
