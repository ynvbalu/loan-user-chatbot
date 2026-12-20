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


def _page_rows(page) -> dict[str, list[_Row]]:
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
        continuation = tuple(line[0][2] for line in baselines[1:])
        row = _Row(cells, xs, continuation, all(bold), round(bottom + height, 1), round(bottom, 1))
        rows.setdefault(key, []).append(row)
    return rows


def _pdf_rows(hit: dict) -> dict[str, list[_Row]]:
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


def _pdf_tables(lines: list[str], layout: dict[str, list[_Row]]):
    for start, line in enumerate(lines):
        # Match each repeated header to the row physically touching it. Text
        # alone cannot identify which part of the page a passage came from.
        previous = [r for r in layout.get(line, ()) if r.bold and not r.continuation]
        if not previous:
            continue
        rows = []
        index = start + 1
        while index < len(lines):
            matches = [(above, row) for above in previous for row in layout.get(lines[index], ())
                       if not row.bold and row.columns == above.columns
                       and round(abs(above.bottom - row.top), 1) <= 0.1]
            if len(matches) != 1:
                break
            above, row = matches[0]
            if not rows:
                columns = above.cells
            end = index + len(row.continuation)
            if tuple(lines[index + 1:end + 1]) != row.continuation:
                break
            values = (*row.cells[:-1], " ".join((row.cells[-1], *row.continuation)))
            rows.append((index, end, values))
            previous = [row]
            index = end + 1
        if rows:
            yield start, columns, rows


def _cells(line: str) -> tuple[str, ...]:
    if "|" not in line:
        return ()
    body = line.strip().removeprefix("|").removesuffix("|")
    return tuple(cell.strip() for cell in re.split(r"(?<!\\)\|", body))


def _markdown_tables(lines: list[str]):
    def divider(index, width):
        if index >= len(lines):
            return False
        cells = _cells(lines[index])
        return len(cells) == width and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)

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
        if len(columns) < 2 or not divider(start + 1, len(columns)):
            continue
        rows = []
        for index in range(start + 2, len(lines)):
            values = _cells(lines[index])
            if len(values) != len(columns) or divider(index + 1, len(columns)):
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
    column: str | None = None


def choices(source: str, hit: dict) -> tuple[list[dict], dict[str, Selection]]:
    """Give each paragraph or table field one ID local to this request."""
    blocks, spans = prepare(hit)
    items = []
    selections = {}

    def register(first: int, support: str, column: str | None = None) -> str:
        identifier = f"{source}.{len(selections) + 1}"
        selections[identifier] = Selection(source, support, spans[first], column)
        return identifier

    for block in blocks:
        if "text" in block:
            identifier = register(block["first_line"], block["text"])
            items.append({"id": identifier, "text": block["text"]})
            continue
        for row in block["rows"]:
            # Keep the row key with each value. Sibling fields (including examples)
            # can appear in the displayed source but cannot license a number.
            cells = row["cells"]
            key = next((name for name in cells if _ROLE_COLUMN.fullmatch(name)), next(iter(cells)))
            subject = cells[key]
            fields = []
            for column, value in cells.items():
                if column != key and subject and value:
                    identifier = register(row["first_line"], f"{subject}\n{value}", column)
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
    unit: str = "loans"
    table: dict | None = None
    notes: tuple[str, ...] = ()


_ROLE_NAME = r"(?:senior (?:loan )?officer|loan officer|operations lead)"
_ROLE_COLUMN = re.compile(r"(?:coverage )?role", re.I)
_ROLE = re.compile(rf"\b(?:(?:junior|trainee|assistant|acting) )?({_ROLE_NAME})s?\b", re.I)
_MARKER = r"(?:\*{1,2}|[†‡]|\[\^?\d{1,3}\])"
_NOTE = re.compile(rf"^\s*({_MARKER}):?\s+(.+?)\s*$")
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
    r"\s+(\d+)\s+(?:active )?(loans?|files?|assignments?)\b", re.I,
)


def roles(text: str) -> set[str]:
    return {m[1].lower().replace("senior officer", "senior loan officer")
            for m in _ROLE.finditer(" ".join(text.split())) if m.start() == m.start(1)}


def _following_notes(lines, start):
    """Stop at the next table or paragraph. Markers are local to their table."""
    index = start
    while index < len(lines):
        match = _NOTE.fullmatch(lines[index])
        if match:
            first = index
            while index + 1 < len(lines):
                following = lines[index + 1]
                if (not following.strip() or not following[0].isspace() or "|" in following
                        or _NOTE.fullmatch(following) or _ITEM.match(following)):
                    break
                index += 1
            # Preserve original whitespace so the entire condition remains citable.
            text = "".join(lines[first:index + 1])[match.start(2):].rstrip()
            yield index, match[1], text
        elif lines[index].strip():
            break
        index += 1


def _table_lines(lines):
    """Locate possible table rows. Only verified PDF geometry can authorize values."""
    ends = {start: rows[-1][1] + 1 for start, _, rows in _markdown_tables(lines)}
    for start, line in enumerate(lines):
        if "|" in line or not re.search(r"\brole\b", line, re.I) or not _LIMIT.search(line):
            continue
        stop = start + 1
        while stop < len(lines) and _ROLE.match(lines[stop].strip()):
            stop += 1
        if stop > start + 1:
            ends[start] = stop
    return sorted(ends.items())


def table_ranges(text: str):
    """Return character offsets for the header, end of rows and end of notes."""
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    for start, stop in _table_lines(lines):
        rows_end = offsets[stop]
        # A blank line may separate the last row and its marked footnotes.
        for index, _, _ in _following_notes(lines, stop):
            stop = index + 1
        yield offsets[start], rows_end, offsets[stop]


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


_UNIT = re.compile(r"\b(loans?|files?|assignments?)\b", re.I)


def _applies_to(text: str, role: str) -> bool:
    # A condition may name an escalation recipient after the actual subject.
    subject = re.split(r"\b(?:ask|consult|notify|contact|escalate to)\b", text, maxsplit=1, flags=re.I)[0]
    subjects = roles(subject)
    return not subjects or role in subjects


def _table_ceilings(label, block, lines, role):
    """A limit needs one role key, a complete value and consistent unit evidence."""
    headers = list(block["rows"][0]["cells"])
    keys = [i for i, name in enumerate(headers) if _ROLE_COLUMN.fullmatch(name)]
    maxima = [i for i, name in enumerate(headers)
              if _MAXIMUM_FIELD.fullmatch(re.sub(_MARKER, "", name).strip())]
    if len(keys) != 1 or len(maxima) != 1 or len(headers) > 12:
        return
    index = maxima[0]
    units = [i for i, name in enumerate(headers) if re.fullmatch(r"units?", name, re.I)]
    if len(units) > 1:
        return
    footnotes = list(_following_notes(lines, block["rows"][-1]["last_line"]))
    prior = []
    for row in block["rows"]:
        values = list(row["cells"].values())
        prior.append(values)
        if len(prior) > 40:
            break
        subject = " ".join(values[keys[0]].split())
        if not all(values) or not re.fullmatch(rf"{_ROLE_NAME}s?(?:\s*{_MARKER})?", subject, re.I):
            continue
        if roles(subject) != {role}:
            continue
        value = re.sub(rf"{_MARKER}(?=\s|$)", "", values[index]).strip()
        number = re.fullmatch(r"(\d+)(?:\s+(?:active )?(?:loans?|files?|assignments?))?", value, re.I)
        if not number:
            continue
        unit_text = values[units[0]] if units else ""
        if units and not re.fullmatch(r"(?:active )?(?:loans?|files?|assignments?)", unit_text, re.I):
            continue
        found = {u.lower().removesuffix("s") + "s" for u in _UNIT.findall(
            f"{headers[index]} {value} {unit_text}")}
        if len(found) != 1:
            continue
        relevant = " ".join(cell for name, cell in zip(headers, values) if not _EXAMPLE.search(name))
        markers = set(re.findall(_MARKER, headers[index] + " " + relevant))
        notes = [cell for name, cell in zip(headers, values)
                 if re.fullmatch(r"(?:exceptions?|conditions?)", name, re.I)]
        for marker in sorted(markers):
            matches = [note for _, key, note in footnotes if key == marker]
            if len(matches) != 1:
                break
            notes.append(matches[0])
        else:
            if any(not note.endswith(".") or not _applies_to(note, role) for note in notes):
                continue
            start = block["header_line"] - 1
            quote = "".join(lines[start:row["last_line"]]).strip()
            table = {"headers": headers, "rows": prior.copy(), "value_column": index}
            yield Ceiling(label, role, number[1], quote, found.pop(), table, tuple(notes))


def _ceilings(label: str, hit: dict, role: str):
    """Use a named maximum field or explicit rule. An example is never a ceiling."""
    if _EXAMPLE.search(hit["heading"]) or _EXCEPTION.search(hit["heading"]):
        return
    lines = hit["text"].splitlines(keepends=True)
    blocks, _ = prepare(hit)
    for block in blocks:
        if "rows" in block:
            yield from _table_ceilings(label, block, lines, role)
            continue
        if _NOTE.fullmatch(block["text"].splitlines()[0]):
            # A note is evidence only through the row that references it.
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", block["text"]):
            text = " ".join(sentence.split())
            if ("|" in text or roles(text) != {role} or _EXAMPLE.search(text) or not _LIMIT.search(text)
                    or _EXCEPTION.search(text) or re.search(r"\b(?:if|not|previous|formerly|obsolete)\b", text, re.I)):
                continue
            # A current count can be mentioned alongside a limit without defining it.
            maximum = _MAXIMUM_RULE.search(text)
            if maximum and len(re.findall(r"\b\d+\b", text)) == 1:
                yield Ceiling(label, role, maximum[1], sentence.strip(), maximum[2].lower().removesuffix("s") + "s")


def workload_rules(question: str, available: dict[str, dict]) -> list[Ceiling]:
    requested = roles(question)
    if len(requested) != 1 or not asks_ceiling(question):
        return []
    role, = requested
    return [rule for label, hit in available.items() for rule in _ceilings(label, hit, role)]


def _condition_sentences(text: str, *, allow_star_bullet: bool):
    """Keep ordinary Markdown list items separate from marked table notes."""
    lines = text.splitlines(keepends=True)
    star_referenced = any("*" in line and not _NOTE.fullmatch(line) for line in lines)
    # Remove whole rows before splitting on sentence boundaries. A second
    # sentence inside another role's example might contain no pipe or role.
    for start, stop in _table_lines(lines):
        for end, marker, _ in _following_notes(lines, stop):
            if marker == "*" and not star_referenced:
                break
            stop = end + 1
        lines[start:stop] = [""] * (stop - start)
    prose = []
    for line in lines:
        note = _NOTE.fullmatch(line)
        if not note:
            prose.append(line.rstrip("\r\n"))
        elif allow_star_bullet and note[1] == "*" and not star_referenced:
            yield note[2]
    yield from re.split(r"(?<=[.!?])\s+|\n(?=[A-Z][A-Z ]{5,}\n)", "\n".join(prose))


def workload_conditions(question: str, evidence: dict[str, dict], rule: Ceiling) -> list[tuple[str, str]]:
    """Keep the whole qualifying sentence, including the action after an if clause."""
    conditions = [(rule.source, note) for note in rule.notes]
    document = evidence[rule.source]["document_id"]
    for label, hit in evidence.items():
        if hit["document_id"] != document or _EXAMPLE.search(hit["heading"]):
            continue
        # Exclude table rows, section labels and clipped continuations from a
        # prose citation. Only a whole sentence may qualify the ceiling.
        # A detached asterisk in another chunk could qualify a different row.
        for sentence in _condition_sentences(hit["text"], allow_star_bullet=not rule.table or label == rule.source):
            sentence = re.sub(r"^[A-Z][A-Z ]{5,}\n", "", sentence).strip()
            text = " ".join(sentence.lower().split())
            if not sentence.endswith((".", "!", "?")) or "|" in sentence or _EXAMPLE.search(text):
                continue
            if not _applies_to(text, rule.role):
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
