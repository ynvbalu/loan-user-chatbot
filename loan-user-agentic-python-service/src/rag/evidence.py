"""Recover structure inside an authorized passage without changing its text or identity."""

import re
from dataclasses import dataclass
from io import BytesIO
from itertools import groupby

from pypdf import PdfReader

from .ingestion import LIBRARY, verified_bytes
from .manifest import IngestionError, read_manifest


@dataclass(frozen=True)
class _Row:
    cells: tuple[str, ...]
    columns: tuple[float, ...]
    continuation: tuple[str, ...]
    bold: bool
    top: float
    bottom: float


def _page_rows(page) -> dict[str, _Row]:
    """Recognize rectangular rows, including line wraps confined to the last cell."""
    rectangles = []
    fragments = []

    def shape(operator, args, cm, tm):
        if operator == b"re" and cm[:4] == [1, 0, 0, 1]:
            x, y, width, height = map(float, args)
            rectangles.append((x + cm[4], y + cm[5], width, height))

    def text(value, cm, tm, font, size):
        if value.strip() and cm[:4] == tm[:4] == [1, 0, 0, 1]:
            bold = "bold" in str((font or {}).get("/BaseFont", "")).lower()
            fragments.append((round(tm[4] + cm[4], 1), round(tm[5] + cm[5], 1), value.strip(), bold))

    page.extract_text(visitor_operand_before=shape, visitor_text=text)
    rows = {}
    duplicates = set()
    for left, bottom, width, height in rectangles:
        parts = [(x, y, s, b) for x, y, s, b in fragments
                 if left <= x < left + width and bottom <= y < bottom + height]
        if len(parts) < 2:
            continue
        baselines = [list(group) for _, group in groupby(parts, key=lambda part: part[1])]
        xs, _, cells, bold = zip(*baselines[0])
        if len(xs) < 2 or tuple(sorted(set(xs))) != xs or any("\n" in s for _, _, s, _ in parts):
            continue
        # A wrap must descend in reading order and stay in the final column.
        if any(len(line) != 1 or line[0][0] != xs[-1] for line in baselines[1:]):
            continue
        heights = [line[0][1] for line in baselines]
        if any(a <= b for a, b in zip(heights, heights[1:])):
            continue
        key = " ".join(cells)
        if key in rows:
            duplicates.add(key)
        continuation = tuple(line[0][2] for line in baselines[1:])
        rows[key] = _Row(cells, xs, continuation, all(bold), round(bottom + height, 1), round(bottom, 1))
    return {key: row for key, row in rows.items() if key not in duplicates}


def _pdf_rows(hit: dict) -> dict[str, _Row]:
    # Resolve paths from the reviewed manifest only. Never open a path from a search result.
    root = LIBRARY.resolve()
    doc = next((d for d in read_manifest(root).documents
                if d.document_id == hit["document_id"] and d.version == hit["version"]), None)
    if (not doc or doc.format != "pdf" or doc.path != hit["path"]
            or doc.section_pages.get(hit["section"]) != hit["page"]):
        return {}
    data = verified_bytes(root, doc)
    try:
        return _page_rows(PdfReader(BytesIO(data), strict=True).pages[hit["page"] - 1])
    except Exception:
        raise IngestionError("Cannot read reviewed PDF layout") from None


def _pdf_tables(lines: list[str], layout: dict[str, _Row]):
    for start, line in enumerate(lines):
        header = layout.get(line)
        if not header or not header.bold or header.continuation:
            continue
        previous = header
        rows = []
        index = start + 1
        while index < len(lines):
            row = layout.get(lines[index])
            # Adjacent rectangles can differ by one rounding unit (a tenth of a point).
            if (not row or row.bold or row.columns != header.columns
                    or round(abs(previous.bottom - row.top), 1) > 0.1):
                break
            end = index + len(row.continuation)
            if tuple(lines[index + 1:end + 1]) != row.continuation:
                break
            values = (*row.cells[:-1], " ".join((row.cells[-1], *row.continuation)))
            rows.append((index, end, values))
            previous = row
            index = end + 1
        if rows:
            yield start, header.cells, rows


def _cells(line: str) -> tuple[str, ...]:
    if "|" not in line:
        return ()
    body = line.strip().removeprefix("|").removesuffix("|")
    return tuple(cell.strip() for cell in re.split(r"(?<!\\)\|", body))


def _markdown_tables(lines: list[str]):
    fence = None
    for start, line in enumerate(lines[:-2]):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
        if fence or "|" not in line:
            continue
        columns = _cells(line)
        divider = _cells(lines[start + 1])
        if (len(columns) < 2 or len(columns) != len(divider)
                or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in divider)):
            continue
        rows = []
        for index in range(start + 2, len(lines)):
            values = _cells(lines[index])
            if len(values) != len(columns):
                break
            rows.append((index, index, values))
        if rows:
            yield start, columns, rows


_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)]|#{1,6})\s+")


def prepare(hit: dict) -> tuple[list[dict], dict[int, tuple[int, int]]]:
    """Build model blocks and a separate map from selectable lines to exact display ranges."""
    lines = hit["text"].splitlines()
    tables = (_markdown_tables(lines) if hit["page"] is None
              else _pdf_tables(lines, _pdf_rows(hit)))
    blocks = []
    context = {}

    def prose(start: int, stop: int) -> None:
        # Keep wrapped conditions and exceptions with the surrounding paragraph or list item.
        while start < stop:
            if not lines[start].strip():
                start += 1
                continue
            end = start + 1
            while end < stop and lines[end].strip() and not _ITEM.match(lines[end]):
                end += 1
            blocks.append({"first_line": start + 1, "last_line": end, "text": "\n".join(lines[start:end])})
            for line in range(start + 1, end + 1):
                context[line] = (start + 1, end)
            start = end

    cursor = 0
    for start, columns, rows in tables:
        if start < cursor or not all(columns) or len({c.casefold() for c in columns}) != len(columns):
            continue
        prose(cursor, start)
        records = []
        for index, end, values in rows:
            records.append({"first_line": index + 1, "last_line": end + 1,
                            "cells": dict(zip(columns, values, strict=True))})
            for line in range(index + 1, end + 2):
                context[line] = (start + 1, end + 1)
        blocks.append({"header_line": start + 1, "rows": records})
        cursor = rows[-1][1] + 1
    prose(cursor, len(lines))
    return blocks, context


@dataclass(frozen=True)
class Selection:
    """One selectable fact and the original line range to show with it."""

    source: str
    support: str
    span: tuple[int, int]


def choices(source: str, hit: dict) -> tuple[list[dict], dict[str, Selection]]:
    """Give each paragraph or table field one ID local to this request."""
    blocks, spans = prepare(hit)
    items = []
    selections = {}

    def register(first: int, support: str) -> str:
        identifier = f"{source}.{len(selections) + 1}"
        selections[identifier] = Selection(source, support, spans[first])
        return identifier

    for block in blocks:
        if "text" in block:
            identifier = register(block["first_line"], block["text"])
            items.append({"id": identifier, "text": block["text"]})
            continue
        for row in block["rows"]:
            # Keep the row key with each value. Sibling fields (including examples)
            # can appear in the displayed source but cannot license a number.
            cells = iter(row["cells"].items())
            key, subject = next(cells)
            fields = []
            for column, value in cells:
                if subject and value:
                    identifier = register(row["first_line"], f"{subject}\n{value}")
                    fields.append({"id": identifier, "column": column, "value": value})
            if fields:
                items.append({"key": {key: subject}, "fields": fields})
    return items, selections


@dataclass(frozen=True)
class Ceiling:
    source: str
    role: str
    value: str
    quote: str


_ROLE_NAME = r"(?:senior (?:loan )?officer|loan officer|operations lead)"
_ROLE = re.compile(rf"\b(?:(?:junior|trainee|assistant|acting) )?({_ROLE_NAME})s?\b", re.I)
_ROLE_COUNT = re.compile(
    rf"how many (?:active )?loans (?:does|do) (?:(?:an?|the) )?{_ROLE_NAME}s? "
    r"(?:currently )?(?:hold|have|manage|carry)(?: now| today| right now)?[.?!]?", re.I,
)
_LIMIT = re.compile(r"\b(?:maximum|max|limit|ceiling|capacity|at most|up to|no more than|capped at)\b", re.I)
_LOAD = re.compile(r"\b(?:work[ -]?loads?|active (?:loans?|files?|assignments?)|caseloads?|capacity)\b", re.I)
_EXAMPLE = re.compile(r"\b(?:examples?|illustration|scenario|worksheet|reconciliation)\b", re.I)
_EXCEPTION = re.compile(r"\b(?:exceptions?|unless|except|only if|during|waivers?)\b", re.I)
RATE_REQUEST = re.compile(r"\b(?:interest rates?|mortgage rates?|apr)\b", re.I)
_MAXIMUM_FIELD = re.compile(
    r"(?:maximum|max|limit|ceiling|capacity|cap)(?: (?:active|workload|loans?|files?|assignments?|per officer))*"
    r"|(?:active |workload )?(?:loans? |files? |assignments? )?(?:limit|ceiling|cap|maximum)", re.I,
)
_MAXIMUM_RULE = re.compile(
    r"\b(?:at most|up to|no more than|capped at|(?:a )?(?:maximum|max|limit|ceiling|cap)"
    r"(?: (?:workload|caseload|capacity|active loans?))?(?: for (?:an? |the )?"
    rf"{_ROLE_NAME}s?)?(?: is| of|:| =| set at)?)"
    r"\s+(\d+)\s+(?:active )?(?:loans?|files?|assignments?)\b", re.I,
)


def roles(text: str) -> set[str]:
    return {m[1].lower().replace("senior officer", "senior loan officer")
            for m in _ROLE.finditer(" ".join(text.split())) if m.start() == m.start(1)}


def asks_role_count(text: str) -> bool:
    return bool(_ROLE_COUNT.fullmatch(" ".join(text.split())))


def asks_ceiling(text: str) -> bool:
    text = " ".join(text.split())
    # A projection with concrete counts needs reasoning about the group, not
    # just a ceiling. Keep those questions on the normal cited answer path.
    if re.search(r"\b\d+\s+(?:active |incoming |more )?(?:loans?|files?|assignments?)\b", text, re.I):
        return False
    return bool((_LOAD.search(text) and _LIMIT.search(text)
                 and (roles(text) or re.search(r"\b(?:work[ -]?load|caseload|loans?)\b", text, re.I)))
                or re.search(r"\b(?:my |maximum )work[ -]?load\b", text, re.I)
                or (roles(text) and re.search(r"\bwork[ -]?load(?: for\b|\??$)", text, re.I))
                or re.search(rf"\bhow many (?:active )?loans (?:can|may) "
                             rf"(?:i|(?:(?:an?|the) )?{_ROLE_NAME}s?) (?:hold|have|manage|carry)\b", text, re.I))


def _ceilings(label: str, hit: dict, role: str):
    """Use a named maximum field or explicit rule. An example is never a ceiling."""
    if _EXAMPLE.search(hit["heading"]) or _EXCEPTION.search(hit["heading"]):
        return
    lines = hit["text"].splitlines(keepends=True)
    blocks, spans = prepare(hit)
    for block in blocks:
        if "rows" in block:
            for row in block["rows"]:
                fields = iter(row["cells"].items())
                _, subject = next(fields)
                if roles(subject) != {role}:
                    continue
                for column, value in fields:
                    if not _MAXIMUM_FIELD.fullmatch(" ".join(column.split())):
                        continue
                    number = re.fullmatch(r"(\d+)(?:\s+(?:active )?(?:loans?|files?|assignments?))?", value, re.I)
                    if number and _LOAD.search(f"{hit['title']} {hit['heading']} {column} {value}"):
                        start, end = spans[row["first_line"]]
                        yield Ceiling(label, role, number[1], "".join(lines[start - 1:end]).strip())
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", block["text"]):
            text = " ".join(sentence.split())
            if (roles(text) != {role} or _EXAMPLE.search(text) or not _LIMIT.search(text)
                    or _EXCEPTION.search(text) or re.search(r"\b(?:if|not|previous|formerly|obsolete)\b", text, re.I)):
                continue
            # A current count can be mentioned alongside a limit without defining it.
            maximum = _MAXIMUM_RULE.search(text)
            if maximum and len(re.findall(r"\b\d+\b", text)) == 1:
                yield Ceiling(label, role, maximum[1], sentence.strip())


def workload_rules(question: str, available: dict[str, dict]) -> list[Ceiling]:
    requested = roles(question)
    if len(requested) != 1 or not asks_ceiling(question):
        return []
    role, = requested
    return [rule for label, hit in available.items() for rule in _ceilings(label, hit, role)]


def workload_conditions(question: str, evidence: dict[str, dict], rule: Ceiling) -> list[tuple[str, str]]:
    """Keep the whole qualifying sentence, including the action after an if clause."""
    conditions = []
    document = evidence[rule.source]["document_id"]
    for label, hit in evidence.items():
        if hit["document_id"] != document or _EXAMPLE.search(hit["heading"]):
            continue
        # Exclude table rows, section labels and clipped continuations from a
        # prose citation. Only a whole sentence may qualify the ceiling.
        for sentence in re.split(r"(?<=[.!?])\s+|\n(?=[A-Z][A-Z ]{5,}\n)", hit["text"]):
            sentence = re.sub(r"^[A-Z][A-Z ]{5,}\n", "", sentence).strip()
            text = " ".join(sentence.lower().split())
            if not sentence.endswith((".", "!", "?")) or "|" in sentence or _EXAMPLE.search(text):
                continue
            # A leading time clause may precede the role. An escalation recipient
            # ("ask the operations lead") is not the subject of the limit.
            subject_text = re.split(r"\b(?:ask|consult|notify|contact|escalate to)\b", text, maxsplit=1)[0]
            subjects = roles(subject_text)
            if subjects and rule.role not in subjects:
                continue
            qualifies = re.search(r"\b(?:if|when)\b", text) and re.search(
                r"\b(?:limit|ceiling|workload|maximum|cap)\b", text)
            exception = (_EXCEPTION.search(hit["heading"]) or _EXCEPTION.search(text)) and (
                _LIMIT.search(text) or _LOAD.search(text) or "waiver" in text)
            if "waiver" in text and not re.search(r"\b(?:exception|waiver)\b", question, re.I):
                exception = False
            closed = "closed" in question.lower() and re.search(r"\bclosed (?:loans|files) are\b", text)
            if (qualifies or exception or closed) and all(" ".join(q.lower().split()) != text for _, q in conditions):
                conditions.append((label, sentence.strip()))
    return conditions


def missing_condition(question: str, conditions: list[tuple[str, str]]) -> bool:
    text = " ".join(quote for _, quote in conditions)
    for requested, evidence in (
        (r"exceed\w*|over the limit", r"exceed\w*|over the limit|above the limit"),
        (r"closed", r"closed"),
        (r"waiver|exception", r"waiver|exception|except|unless|during|only if"),
    ):
        if re.search(rf"\b(?:{requested})\b", question, re.I) and not re.search(rf"\b(?:{evidence})\b", text, re.I):
            return True
    return False


_RATE_VALUE = re.compile(
    r"\b(?P<kind>interest rate|mortgage rate|apr)"
    r"(?: (?:on|for) (?:an? |the )?(?:\d+[ -]year )?(?:fixed[ -]rate )?mortgages?)?"
    r"(?: is| of|:| =| set at)? (?P<value>\d+(?:\.\d+)?%)(?!\w)", re.I,
)


def documented_rates(question: str, available: dict[str, dict]) -> dict[str, set[tuple[str, str]]]:
    """Bind the quoted rate to a direct statement about the requested product and term."""
    term = re.search(r"\b(\d+)[ -]year\b", question, re.I)
    apr = bool(re.search(r"\bapr\b", question, re.I))
    rates: dict[str, set[tuple[str, str]]] = {}
    for label, hit in available.items():
        for sentence in re.split(r"(?<=[.!?])\s+", hit["text"]):
            statement = " ".join(sentence.split())
            scope = (hit["heading"] + " " + statement).lower()
            if _EXAMPLE.search(scope):
                continue
            if re.search(r"\b(?:hypothetical|sample|illustrative|not|previous|formerly|expired)\b", scope):
                continue
            if "mortgage" in question.lower() and "mortgage" not in scope:
                continue
            if term and set(re.findall(r"\b(\d+)[ -]year\b", scope)) != {term[1]}:
                continue
            for rate in _RATE_VALUE.finditer(statement):
                if (rate["kind"].lower() == "apr") == apr:
                    rates.setdefault(rate["value"], set()).add((label, statement.rstrip(".")))
    return rates
