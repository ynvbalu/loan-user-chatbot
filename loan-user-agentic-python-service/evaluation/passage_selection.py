"""Choose evidence within a fixed set of eligible policy passages."""

import re

from evaluation.document_retrieval import edition
from evaluation.rule_ranking import _role
from src.rag.hybrid_search import terms
from src.rag.manifest import Source
from src.rag.search import TOP_K

# Small domain vocabulary shared by questions and headings. A confirmation
# alone does not imply that an operation failed or that a retry is safe.
_RESPONSE = r"(?:reply|response|answer|message)"
_RECOVERY = re.compile(
    rf"\b(?:recover|recovery|retry|retrying)\b"
    rf"|\b(?:no|missing|lost|lose)\s+(?:(?:the|my|a)\s+)?{_RESPONSE}\b"
    rf"|\b{_RESPONSE}\s+(?:(?:is|was|has|went)\s+)?(?:lost|missing|disappeared|vanished)\b"
    rf"|\b(?:never|didn't|did not)\s+(?:see|saw|receive|received|get|got)\s+"
    rf"(?:(?:a|an|the|any)\s+)?{_RESPONSE}\b",
    re.IGNORECASE,
)


def _numbers(text: str) -> set[str]:
    return {word for word in terms(text) if word.isdecimal()}


def select_passages(question: str, ranked: list[dict], baseline: list[dict],
                    sources: dict[tuple[str, str], Source], openings: set[str]) -> list[dict]:
    """Keep a stable permutation of MiniLM candidates. Only the first five are scored."""
    def section(h):
        return edition(h), h["section"]

    def role(h):
        return _role(sources[edition(h)], h["section"])

    ids = {h["chunk_id"] for h in ranked}
    if len(ids) != len(ranked) or len(ids) != len(baseline) or ids != {h["chunk_id"] for h in baseline}:
        raise ValueError("Passage selection requires the same unique candidates")
    starts = {section(h): h for h in ranked if h["chunk_id"] in openings}
    top = baseline[:TOP_K]
    selected = {}

    def take(hit):
        selected.setdefault(hit["chunk_id"], hit)

    # If a reply was lost, rank recovery instructions ahead of routine confirmation.
    if _RECOVERY.search(question):
        for hit in ranked:
            if role(hit) != "navigation" and _RECOVERY.search(hit["heading"]):
                take(starts.get(section(hit), hit))

    # Preserve the rule block, including evidence from a second manual.
    for hit in top:
        if role(hit) == "rule":
            take(hit)

    # A strong keyword hit can cover another part of a multi-manual question.
    manuals = {edition(h) for h in top if role(h) == "rule"}
    for hit in ranked:
        if hit.get("bm25_rank") == 1 and role(hit) == "rule" and edition(hit) in manuals:
            take(starts.get(section(hit), hit))

    # Prefer illustrations or decision tables containing the requested amount.
    numbers = _numbers(question)
    short = ranked[:2 * TOP_K]
    if numbers:
        for kind in ("example", "procedure"):
            for hit in short:
                if role(hit) == kind and numbers & _numbers(hit["text"]):
                    take(hit)
                    break

    # Prefer an additional rule backed by all three rankings to a weak example.
    for hit in short:
        if (role(hit) == "rule" and edition(hit) in manuals
                and all(h is not None and h <= len(short)
                        for h in (hit.get("dense_rank"), hit.get("bm25_rank")))):
            take(starts.get(section(hit), hit))

    for hit in top:
        if role(hit) == "example":
            opening = starts.get(section(hit))
            if opening and opening["rank"] <= TOP_K:
                take(opening)
        take(hit)
    # Beyond the cutoff, retain the original order for diagnostics.
    selected = dict(list(selected.items())[:TOP_K])
    for hit in baseline:
        take(hit)
    return [dict(h, rank=i) for i, h in enumerate(selected.values(), 1)]
