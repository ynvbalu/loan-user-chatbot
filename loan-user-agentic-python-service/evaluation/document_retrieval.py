"""Select up to three eligible manual editions before reranking their passages."""

import re
from collections import defaultdict

from evaluation.minilm import rerank
from evaluation.rule_ranking import _role
from src.rag import hybrid_search as hybrid
from src.rag import search
from src.rag.manifest import Source

MAX_MANUALS = 3
Edition = tuple[str, str]


def edition(hit: dict) -> Edition:
    return hit["document_id"], hit["version"]


def profiles(chunks: list[dict], sources: dict[Edition, Source]) -> list[dict]:
    """Build short local profiles from permitted section openings only."""
    sections = defaultdict(dict)
    for chunk in sorted(chunks, key=lambda h: (int(h["section"]), h["start"])):
        key = edition(chunk)
        if _role(sources[key], chunk["section"]) != "navigation":
            sections[key].setdefault(chunk["section"], chunk)
    cards = []
    for key, parts in sorted(sections.items()):
        source = sources[key]
        summary = []
        for n, chunk in parts.items():
            snippet = chunk["heading"]
            if _role(source, n) in ("rule", "faq"):
                snippet += " " + " ".join(chunk["text"].split()[:24])
            summary.append(snippet)
        cards.append(dict(document_id=key[0], version=key[1], title=source.title,
                          heading=source.department, text=" ".join(summary)))
    return cards


def _faq_targets(primary, dense, lexical, order, sources):
    """Use one highly ranked FAQ entry as a directory, never as access authority."""
    mentions = {}
    weights = defaultdict(float)
    common = {h["chunk_id"] for h in dense[:search.TOP_K]} & {
        h["chunk_id"] for h in lexical[:search.TOP_K]
    }
    for hits in (dense, lexical):
        for hit in hits[:search.TOP_K]:
            if (hit["chunk_id"] not in common or edition(hit) != primary
                    or _role(sources[primary], hit["section"]) != "faq"):
                continue
            targets = []
            for name in re.findall(r"(?<![\w-])[A-Z][A-Z0-9-]*-[0-9]+(?![\w-])", hit["text"]):
                matches = [key for key in order if key[0] == name and key != primary]
                if len(matches) == 1 and matches[0] not in targets:
                    targets.append(matches[0])
            if targets:
                mentions[hit["chunk_id"]] = targets
                weights[hit["chunk_id"]] += 1 / (1 + hit["rank"])
    return mentions[max(weights, key=weights.get)] if weights else []


def shortlist(dense: list[dict], lexical: list[dict], cards: list[dict],
              sources: dict[Edition, Source]) -> tuple[list[Edition], list[Edition]]:
    """One vote per edition per ranking so longer manuals cannot collect extra votes."""
    scores = defaultdict(float)
    eligible = {edition(hit) for hit in dense}
    for hits in (dense, lexical, cards):
        seen = set()
        for hit in hits:
            key = edition(hit)
            if key in eligible and key not in seen:
                scores[key] += 1 / (1 + hit["rank"])
                seen.add(key)
    order = sorted(scores, key=lambda key: (-scores[key], key))
    if not order:
        return [], []
    targets = _faq_targets(order[0], dense, lexical, order, sources)[:MAX_MANUALS - 1]
    chosen = list(dict.fromkeys([order[0], *targets, *order]))
    return chosen[:MAX_MANUALS], targets


def rank_documents(question: str, chunks: list[dict], dense: list[dict], lexical: list[dict],
                   sources: dict[Edition, Source], scorer) -> tuple[list[Edition], list[Edition], list[dict]]:
    """Return the shared MiniLM order for both selectors in the same verified scope."""
    if not dense:
        return [], [], []
    scope = {h["chunk_id"]: edition(h) for h in chunks}
    if (len(scope) != len(chunks) or len(dense) != len(scope)
            or {h["chunk_id"]: edition(h) for h in dense} != scope
            or any(scope.get(h["chunk_id"]) != edition(h) for h in lexical)):
        raise ValueError("Inconsistent document scope")
    cards = rerank(question, profiles(chunks, sources), scorer)
    chosen, targets = shortlist(dense, lexical, cards, sources)

    def restrict(hits):
        selected = (h for h in hits if edition(h) in chosen)
        return [dict(h, rank=i) for i, h in enumerate(selected, 1)]

    candidates = hybrid.fuse(restrict(dense), restrict(lexical))
    return chosen, targets, rerank(question, candidates, scorer)
