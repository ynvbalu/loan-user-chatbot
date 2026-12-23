"""Exact table retrieval for a dated application in the verified training snapshot."""
import re

from src.rag.citations import passage_quote

from .policy_models import (DOCUMENT_HEADER, ITEMS, Clause, Edition, iso_day, table_rows,
                            verify_rules)


class NoCoverage(ValueError):
    """No edition covers the requested day. Never substitute today's edition."""


class UnsupportedProduct(ValueError):
    """No exact row in the selected checklist."""


def retrieve(snapshot: dict, document_id: str, day: str) -> tuple[Edition, tuple[Clause, ...]]:
    as_of = iso_day(snapshot["as_of"])
    if iso_day(day) > as_of:
        raise NoCoverage
    candidates = []
    for status in ("active", "archived"):
        for key, doc in snapshot[status].items():
            if doc["document_id"] != document_id:
                continue
            end = doc.get("effective_until")
            if iso_day(doc["effective_from"]) <= day and (end is None or day < iso_day(end)):
                candidates.append((status, key, doc))
    if not candidates:
        raise NoCoverage
    # Count overlapping candidates before filtering. A stale duplicate is still ambiguous.
    (status, key, doc), = candidates
    edition = Edition(**{k: doc.get(k) for k in Edition.model_fields})
    edition.require_coverage(day, as_of)
    if (status != edition.status or key != f"{document_id}@{edition.version}"
            or doc["classification"] != "public-training" or doc["basis"] != "fictional"):
        raise ValueError("Invalid training source")

    clauses = []
    for section in ("1", "2"):
        part, = [s for s in doc["sections"] if s["section"] == section]
        quote = part["text"].partition("\nTERMS USED IN THIS STANDARD")[0].strip()
        source = f"{key}/{section}"
        verified = passage_quote({**doc, **part, "chunk_id": source}, source, quote)["citations"][0]
        clauses.append(Clause(**{k: verified[k] for k in Clause.model_fields}))
    return edition, tuple(clauses)


def receipt_scope(edition: Edition, clauses: tuple[Clause, ...], requested: str) -> tuple[str, list[str]]:
    """Find which dates can affect retrieval before the single model call.

    Use the document vocabulary and cited cells. An unrelated later receipt must
    never select a different SLA. The specialist must independently select the same items.
    """
    row = table_rows(clauses[0], DOCUMENT_HEADER).get(requested.casefold())
    if not row:
        raise UnsupportedProduct
    label, cells = row.split(" loan ", 1)
    product = label + " loan"
    common = re.match(r"Every file needs an (.+?) and an (.+?)\.", clauses[0].quote, re.I)
    if not common:
        raise ValueError("Unknown checklist layout")
    extra, desk, suffix = cells.rsplit(" ", 2)
    vocabulary = {name.casefold(): name for name in ITEMS}
    names = [vocabulary[name.casefold()] for name in (*common.groups(), *extra.split(" and "))]
    verify_rules(clauses, product, names, f"{desk} {suffix}", None, edition, None)
    return product, names
