"""Compare a context-sensitive top five against the frozen passage selector."""

import re

from evaluation.document_retrieval import Edition, edition
from evaluation.passage_selection import _RECOVERY, select_passages
from evaluation.rule_ranking import _role, prioritize
from src.rag import search
from src.rag.manifest import Source

# A starting quantity and a projected total can be different facts in one example.
_START = re.compile(
    r"\b(?:has|holds?|holding|carrying|with|at|covering|already|manages?)\s+"
    r"(\d+(?:,\d{3})*)\b(?![.,:]\d)", re.IGNORECASE,
)


def _starting_counts(text: str) -> set[str]:
    active = re.findall(r"(?<![\w.,-])(\d+(?:,\d{3})*)\s+(?:active|open|current|live)\b", text, re.I)
    return {value.replace(",", "") for value in _START.findall(text) + active}


def _mentions(text: str, document: str) -> bool:
    return bool(re.search(r"(?<![\w-])" + re.escape(document) + r"(?![\w-])", text))


def _companion(question, top, eligible, sources):
    """Follow at most one reviewed reference, exclusively within the dated scope."""
    editions = {}
    starts = {}
    for chunk in eligible:
        key = edition(chunk)
        editions.setdefault(key[0], set()).add(key)
        if chunk["start"] == 0 and _role(sources[key], chunk["section"]) == "rule":
            starts[key, chunk["section"]] = chunk

    covered = {(edition(h), h["section"]) for h in top}
    represented = {edition(h) for h in top}
    for hit in top:
        key = edition(hit)
        if _role(sources[key], hit["section"]) != "rule":
            continue
        for link in sources[key].related:
            matches = editions.get(link.document_id, set())
            if len(matches) != 1:
                continue
            target = next(iter(matches))
            ref = target, link.section
            if ref in covered or ref not in starts:
                continue
            if _mentions(hit["text"], target[0]) and (hit["rank"] == 1 or target in represented):
                return starts[ref]
            # Recovery instructions can be in another manual that refers back
            # to this rule. Require both the reverse link and an inline citation.
            if _RECOVERY.search(question) and _RECOVERY.search(hit["heading"]):
                if not any(back.document_id == key[0] and back.section == hit["section"]
                           for back in sources[target].related):
                    continue
                for (doc, section), chunk in starts.items():
                    if (doc == target and (doc, section) not in covered
                            and _RECOVERY.search(chunk["heading"]) and _mentions(chunk["text"], key[0])):
                        return chunk
    return None


def refine(question: str, candidates: list[dict], baseline: list[dict], chunks: list[dict],
           sources: dict[Edition, Source]) -> list[dict]:
    """Use ranking agreement, quantity context and verified links without another model call."""
    top = baseline[:search.TOP_K]
    if not top:
        return []
    allowed = {h["chunk_id"]: edition(h) for h in chunks}
    if any(allowed.get(h["chunk_id"]) != edition(h) for h in candidates + top):
        raise ValueError("Candidate outside the verified scope")
    primary = edition(candidates[0])
    first_keyword = next((h for h in candidates if h.get("bm25_rank") == 1), None)
    if (first_keyword and edition(first_keyword) == primary and edition(top[0]) != primary
            and not any(edition(h) == edition(top[0]) for h in candidates[:search.TOP_K])
            and any(edition(h) == primary and _role(sources[primary], h["section"]) == "rule"
                    for h in candidates[:search.TOP_K])):
        openings = {h["chunk_id"] for h in chunks if h["start"] == 0}
        rules = prioritize(candidates, sources, openings, preferred=primary)
        top = select_passages(question, candidates, rules, sources, openings)[:search.TOP_K]

    counts = _starting_counts(question)
    if counts:
        for i, hit in enumerate(top):
            key = edition(hit)
            if (_role(sources[key], hit["section"]) != "example"
                    or counts & _starting_counts(hit["text"])):
                continue
            for alternative in candidates[:2 * search.TOP_K]:
                if (edition(alternative) == key and _role(sources[key], alternative["section"]) == "example"
                        and counts & _starting_counts(alternative["text"])
                        and all(h["chunk_id"] != alternative["chunk_id"] for h in top)):
                    top[i] = alternative
                    break

    extra = _companion(question, top, chunks, sources)
    if extra:
        top = top[:search.TOP_K - 1] + [search.passage(extra)]
    return [dict(h, rank=i) for i, h in enumerate(top, 1)]
