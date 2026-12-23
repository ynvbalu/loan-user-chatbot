"""Verify Mistral's proposed spans against the fictional PDF before normalizing them."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import re
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from .pdf_check import MAX_BYTES, MAX_PAGES, MAX_TEXT
from .supervisor import Contract, Decision, ValidationSummary

# This is the result contract. There is no vocabulary of input headings.
CORE = ("product", "amount", "currency", "rate", "term", "received", "reference")
FieldName = Literal[
    "product", "amount", "currency", "rate", "term", "received", "reference",
    "asset_cost", "purpose", "cash_flow", "document_date",
    "item:Application form", "item:Income summary", "item:Business profile",
    "item:Cash-flow summary", "item:Property summary", "item:Valuation", "item:Expense summary",
]
MAX_FACTS = 48
_CURRENCIES = r"USD|CAD|EUR|GBP|INR"
_UNIT = rf"{_CURRENCIES}|[$€£₹]"
_MONEY = re.compile(rf"(?:({_UNIT})\s*)?"
                    r"([0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,3}(?: [0-9]{3})+|[0-9]{1,15})"
                    r"(\.[0-9]{1,2})?"
                    rf"(?:\s*({_UNIT}))?", re.I)
_CODES = {"€": "EUR", "£": "GBP", "₹": "INR"}
_QUALIFIERS = {
    "amount": (re.compile(rf"(?:\b(?:{_CURRENCIES})\s+|[$€£₹]\s*)$", re.I),
               re.compile(rf"\s*(?:\b(?:{_CURRENCIES})\b|[$€£₹])", re.I)),
    "rate": (re.compile(r"\b(?:fixed|variable)\s+$", re.I),
             re.compile(r"\s*(?:fixed|variable)\b", re.I)),
}


class PageText(Contract):
    texts: tuple[str, ...] = Field(min_length=1, max_length=MAX_PAGES, repr=False)

    @field_validator("texts")
    @classmethod
    def usable_pages(cls, texts):
        if sum(len(p.encode()) for p in texts) > MAX_TEXT or any(not p.strip() for p in texts):
            raise ValueError("Invalid application pages")
        return texts


class Fact(Contract):
    field: FieldName
    page: int = Field(ge=1, le=MAX_PAGES)
    value: str = Field(min_length=1, max_length=96, repr=False)
    quote: str = Field(min_length=1, max_length=200, repr=False)
    uncertain: bool


class Evidence(Contract):
    page: int = Field(ge=1, le=MAX_PAGES)
    value: str = Field(min_length=1, max_length=96)
    quote: str = Field(min_length=1, max_length=200)
    # Preserve the unit of this exact amount without parsing its surrounding quote.
    amount_currency: str | None = Field(default=None, exclude=True)


class ApplicationField(Contract):
    key: FieldName
    status: Literal["supported", "missing", "conflict", "verify"]
    evidence: tuple[Evidence, ...]
    invalid_pages: tuple[int, ...]


class ExtractionResult(Contract):
    request_id: UUID
    validation_id: UUID
    byte_count: int = Field(ge=1, le=MAX_BYTES)
    pages: int = Field(ge=1, le=MAX_PAGES)
    fields: tuple[ApplicationField, ...] = Field(repr=False)
    decisions: tuple[Decision, ...]
    validation: ValidationSummary
    model_calls: int = Field(ge=0, le=1)
    transfer_cancelled: bool
    replayed: bool = False

    @model_validator(mode="after")
    def verified_run(self):
        # A receipt can replay with zero calls only after the original run was checked.
        checks = self.validation.checks
        if (self.validation.revision != 1 or len(checks) != 1 or checks[0].worker != "extract"
                or checks[0].output_valid != bool(self.fields) or (self.replayed and self.model_calls)):
            raise ValueError("Unexpected extraction checks")
        stop = Decision(step="manual_review", reason="unverified")
        if self.fields:
            keys = {field.key for field in self.fields}
            if (not checks[0].input_valid or (not self.replayed and self.model_calls != 1)
                    or len(keys) != len(self.fields) or not keys.issuperset(CORE)):
                raise ValueError("Unverified extraction result")
            stop = (Decision(step="show_fields", reason="fields_ready")
                    if all(field.status == "supported" for field in self.fields)
                    else Decision(step="needs_evidence", reason="fields_incomplete"))
        if self.decisions != (Decision(step="extract", reason="application_validated"), stop):
            raise ValueError("Inconsistent extraction route")
        return self


def _words(text: str) -> str:
    return " ".join(text.split())


def _span(text: str, span: str) -> re.Match | None:
    # A valid substring cannot be only part of a word, decimal or grouped number.
    if not span:
        return None
    return re.search(r"(?<!\w)(?<!\d[.,])" + re.escape(span) + r"(?!\w|[.,]\d)", text)


_UNCONFIRMED_RECEIPT = re.compile(
    r"\b(?:expected|awaiting|pending|missing|requested|outstanding|rejected|due|scheduled|"
    r"anticipated|unconfirmed|unreceived|not (?:yet )?(?:received|provided|submitted|accepted))\b", re.I)


def _proof(fact: Fact, pages: tuple[str, ...]) -> tuple[str, str] | None:
    quote, value = _words(fact.quote), _words(fact.value)
    if fact.page > len(pages):
        raise ValueError("Unknown application page")
    lines = pages[fact.page - 1]
    page = lines.replace("\n", " ")
    cited = _span(page, quote)
    match = _span(quote, value)
    if not match or not _span(page, value):
        raise ValueError("Unverified application citation")
    if not cited:
        # The value is on this page, but the quoted context cannot be reproduced.
        # Never show the proposed value or quote, or search a different page.
        return None
    if fact.field == "received" or fact.field.startswith("item:"):
        # A shortened quote can silently drop "Expected:" or "(not received)".
        # Preserve line boundaries so another entry's status does not bleed over.
        for occurrence in cited.re.finditer(page):
            start = lines.rfind("\n", 0, occurrence.start()) + 1
            end = lines.find("\n", occurrence.end())
            if _UNCONFIRMED_RECEIPT.search(page, start, end if end >= 0 else len(page)):
                return None
    before = page[:cited.start() + match.start()]
    after = page[cited.start() + match.end():]
    if fact.field in ("amount", "asset_cost", "cash_flow", "rate"):
        # Do not turn a signed number, percentage or scaled amount into a smaller positive sum.
        if (re.search(r"[-−(]\s*(?:(?:[A-Z]{3}|[$£€₹])\s*)?$", before)
                or (value[0].isdigit() and before.endswith("."))
                or (re.search(r"\d $", before) and re.match(r"\d{3}(?!\d)", value))
                or (value[-1].isdigit() and re.match(r" \d{3}(?!\d)", after))
                or re.match(r"\s*(?:%|[-−]|(?:hundred|thousand|million|billion|k|m|mn|bn)\b)", after, re.I)):
            raise ValueError("Partial numeric value")
    if fact.field == "term":
        # Check the page, since a shortened quote can hide part of a duration.
        if (re.search(r"\b(?:" + "|".join(_TENS) + r")[ -]$", before, re.I)
                or re.search(r"\byears?,? (?:and )?$", before, re.I)
                or re.match(r",? (?:and )?(?:\d+|[a-z-]+) months?\b", after, re.I)):
            raise ValueError("Partial duration")
    if fact.field == "reference" and (re.search(r"\w[-_]$", before) or re.match(r"[-_]\w", after)):
        raise ValueError("Partial reference")
    if fact.field in _QUALIFIERS:
        # A bare number can omit its currency or hide a fixed/variable disagreement.
        # Only extend the value inside the exact quote, never the citation itself.
        if _span(quote[match.end():], value):
            return None  # The quote does not identify which occurrence the model meant.
        left, right = _QUALIFIERS[fact.field]
        prefix, suffix = left.search(before), right.match(after)
        start = prefix.start() if prefix else len(before)
        end = cited.start() + match.end() + (suffix.end() if suffix else 0)
        if start < cited.start() or end > cited.end():
            return None
        value = page[start:end]
    return quote, value


def _date(raw: str) -> str:
    for fmt in ("%d %B %Y", "%d %b %Y", "%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("Missing or ambiguous date")


_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
          "fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def _duration(raw: str) -> str:
    match = re.fullmatch(r"([1-9][0-9]{0,2}|[a-z]+(?:[- ][a-z]+)?) (months?|years?)", raw.lower())
    if not match:
        raise ValueError("Invalid term")
    number, unit = match.groups()
    if number.isdigit():
        count = int(number)
    elif number in _SMALL:
        count = _SMALL.index(number)
    else:
        tens, _, ones = number.replace("-", " ").partition(" ")
        count = 10 * (_TENS.index(tens) + 2)
        if ones:
            count += _SMALL[1:10].index(ones) + 1
    if count == 0:
        raise ValueError("Empty term")
    return f"{count * (12 if unit.startswith('year') else 1)} months"


def normalize_value(key: str, raw: str) -> dict[str, str]:
    if key in ("received", "document_date") or key.startswith("item:"):
        return {key: _date(raw)}
    if key in ("amount", "asset_cost", "cash_flow"):
        m = _MONEY.fullmatch(raw)
        if m:
            prefix, whole, cents, suffix = m.groups()
            amount = Decimal(whole.replace(",", "").replace(" ", "") + (cents or ""))
            if (amount > 0 or key == "cash_flow") and amount < 10**15 and not (prefix and suffix):
                values = {key: f"{amount:,.2f}"}
                code = (prefix or suffix or "").upper()
                if key == "amount" and code and code != "$":
                    values["currency"] = _CODES.get(code, code)
                return values
    if key == "currency" and raw.upper() in {"USD", "EUR", "GBP", "CAD", "INR"}:
        return {key: raw.upper()}
    if key in ("product", "purpose") and any(c.isalpha() for c in raw):
        return {key: raw}
    if key == "term":
        return {key: _duration(raw)}
    if key == "rate" and (prefix := re.fullmatch(r"(fixed|variable) (.+%)", raw.lower())):
        raw = f"{prefix[2]} {prefix[1]}"
    if key == "rate" and (m := re.fullmatch(
            r"([0-9]{1,3}(?:\.[0-9]{1,5})?|\.[0-9]{1,5})\s*%( fixed| variable)?", raw.lower())):
        if Decimal(m[1]) <= 100:
            return {key: f"{Decimal(m[1]).normalize():f}%{m[2] or ''}"}
    if key == "reference" and re.fullmatch(r"(?=.*[0-9])[A-Za-z0-9_-]{2,40}", raw):
        return {key: raw}
    raise ValueError("Unverified application value")


def bind(source: PageText, facts: tuple[Fact, ...]) -> tuple[ApplicationField, ...]:
    pages = tuple("\n".join(_words(line) for line in text.splitlines() if line.strip())
                  for text in source.texts)
    keys = dict.fromkeys(CORE)
    evidence = defaultdict(list)
    uncertain = defaultdict(list)
    invalid = defaultdict(set)
    for fact in facts:
        key = fact.field
        keys[key] = None
        verified = _proof(fact, pages)
        if verified is None:
            invalid[key].add(fact.page)
            continue
        quote, raw = verified
        try:
            values = normalize_value(key, raw)
        except ValueError:
            invalid[key].add(fact.page)
            continue
        for name, value in values.items():
            proof = Evidence(page=fact.page, value=value, quote=quote,
                             amount_currency=values.get("currency") if name == "amount" else None)
            if fact.uncertain:
                uncertain[name].append(proof)
            elif proof not in evidence[name]:
                evidence[name].append(proof)
    fields = []
    for key in keys:
        items = evidence[key]
        # An uncertain reading must never stand alone as a supported result. When
        # actual values disagree, retain all cited alternatives for the reviewer.
        count = len({item.value for item in items + uncertain[key]})
        if count > 1:
            items = list(dict.fromkeys(items + uncertain[key]))
        else:
            invalid[key].update(item.page for item in uncertain[key])
        items.sort(key=lambda item: item.page)
        status = ("conflict" if count > 1 else "verify" if invalid[key] else
                  "supported" if count else "missing")
        fields.append(ApplicationField(key=key, status=status, evidence=tuple(items),
                                       invalid_pages=tuple(sorted(invalid[key]))))
    return tuple(fields)
