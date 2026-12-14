"""Compare Riverglass operating rules with the examples that illustrate them."""

import re

from src.rag.manifest import Source
from src.rag.search import TOP_K


def _role(source: Source, section: str) -> str:
    """Interpret only the reviewed Riverglass templates."""
    number = int(section)
    if number >= 9:
        return "navigation"
    if number in (7, 8) or source.sections[section].casefold() == "worked example":
        return "example"
    if source.sections.get("1", "").endswith("?"):
        return "faq"
    if number <= 3 or (source.format == "md" and number <= 5):
        return "rule"
    return "procedure"


def _priority(hit: dict) -> tuple:
    # A rule may be easy to locate semantically but hard to recognize in isolation.
    dense = hit.get("dense_rank") or float("inf")
    return min(dense, hit["rank"]), dense, hit["rank"]


def prioritize(ranked: list[dict], sources: dict[tuple[str, str], Source],
               openings: set[str], *, directory: tuple[str, str] | None = None,
               preferred: tuple[str, str] | None = None) -> list[dict]:
    """Reorder only already permitted candidates. Never follow a link outside the pool."""
    def source_key(hit):
        return hit["document_id"], hit["version"]

    def role(hit):
        return _role(sources[source_key(hit)], hit["section"])

    rules = sorted((h for h in ranked if role(h) == "rule"), key=_priority)
    if not rules:
        return ranked

    lead = rules[0]
    if preferred is not None:
        lead = next((h for h in rules if source_key(h) == preferred and h["rank"] <= TOP_K), lead)
    if _priority(lead)[0] > TOP_K:
        # Only a corroborated FAQ pointer can supply a missing lead. Use the
        # best actual rule from that edition without altering retrieval scores.
        lead = next((h for h in rules if source_key(h) == directory), None)
        if lead is None:
            return ranked
    primary = source_key(lead)
    selected = []
    sections = set()

    def take(hit):
        key = source_key(hit), hit["section"]
        if key not in sections and len(selected) < TOP_K:
            selected.append(hit)
            sections.add(key)

    # Keep a compact block of operating rules around the strongest rule.
    nearby = sorted((h for h in rules if source_key(h) == primary),
                    key=lambda h: abs(int(h["section"]) - int(lead["section"])))
    for hit in nearby:
        take(hit)
        if len(selected) == 3:
            break

    # A direct MiniLM match takes precedence over a link, then dense-only hits.
    other = [h for h in rules if source_key(h) != primary]
    second = next((h for h in other if h["rank"] <= TOP_K), None)
    if second is None:
        second = _linked_rule(selected, sources[primary], ranked, other)
    if second is None:
        second = next((h for h in other if _priority(h)[0] <= TOP_K), None)
    if second:
        take(second)

    # A continuation can identify a rule but omit the condition at its start.
    # Resolve only to openings that survived both scope and candidate selection.
    starts = {(source_key(h), h["section"]): h for h in rules if h["chunk_id"] in openings}
    selected = [starts.get((source_key(h), h["section"]), h) for h in selected]

    # Preserve strong examples across manuals before adding more procedures.
    # Prefer the selected manuals within each group.
    manuals = {source_key(h) for h in selected}
    support = sorted(ranked[:TOP_K], key=lambda h: (
        role(h) != "example", source_key(h) not in manuals,
    ))
    seen = {}
    for hit in support:
        kind = role(hit)
        key = source_key(hit), kind
        section = hit["section"]
        if kind == "navigation" or (source_key(hit), section) in sections:
            if kind == "example" and seen.get(key) == section and len(selected) < TOP_K:
                selected.append(hit)
            continue
        if key not in seen:
            take(hit)
            seen[key] = section
    for hit in ranked:
        if len(selected) == TOP_K:
            break
        if role(hit) != "navigation":
            take(hit)
    chosen = {h["chunk_id"] for h in selected}
    ordered = selected + [h for h in ranked if h["chunk_id"] not in chosen]
    return [dict(h, rank=i) for i, h in enumerate(ordered, 1)]


def _linked_rule(selected: list[dict], source: Source, ranked: list[dict], other: list[dict]) -> dict | None:
    relevant = {h["document_id"] for h in ranked if _priority(h)[0] <= TOP_K}
    for link in source.related:
        if link.document_id not in relevant:
            continue
        pattern = r"(?<![\w-])" + re.escape(link.document_id) + r"(?![\w-])"
        if any(re.search(pattern, h["text"]) for h in selected):
            for hit in other:
                if hit["document_id"] == link.document_id and hit["section"] == link.section:
                    return hit
    return None
