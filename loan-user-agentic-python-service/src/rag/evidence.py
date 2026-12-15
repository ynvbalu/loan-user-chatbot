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
