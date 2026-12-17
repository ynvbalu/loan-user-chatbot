"""Local second opinion for list entries and redundant standalone citations."""

import math
from collections import defaultdict

from src.rag.financial_clauses import parent_links
from src.rag.hybrid_search import terms


def _scores(scorer, question, pool):
    scores = scorer(question, pool)
    if len(scores) != len(pool) or not all(math.isfinite(v) for v in scores):
        raise ValueError("Invalid local citation scores")
    return scores


def _standalone(question, hits, selected, scorer):
    if len(selected) < 2:
        return selected
    rows = [hits[i] for i in selected]
    citations = [row["citation"] for row in rows]
    scope = {(c.get("issuer"), c["edition"], c["authority"]) for c in citations}
    if len(scope) != 1 or not citations[0].get("issuer"):
        return selected
    links = parent_links(rows)
    protected = set(links) | set(links.values())
    query = set(terms(question))
    overlap = [query.intersection(terms(row["text"])) for row in rows]
    # Never discard a passage that alone mentions a requested term.
    if len(protected) == len(rows):
        return selected
    # Shared headings cannot distinguish pages within the same provision.
    different = len({(c["source_id"], c["heading"]) for c in citations}) > 1
    pool = [dict(document_id=c["source_id"] if different else "",
                 title=c["title"] if different else "", heading=c["heading"] if different else "",
                 text=row["text"]) for row, c in zip(rows, citations, strict=True)]
    scores = _scores(scorer, question, pool)
    keep = [i for i, value in enumerate(scores) if value >= 0]
    if not keep:
        return selected
    covered = set().union(*(overlap[i] for i in keep))
    return [index for i, index in enumerate(selected)
            if i in protected or i in keep or not overlap[i].issubset(covered)]


def review(question, hits, selected, scorer):
    """Review related list items first, then check redundant standalone passages."""
    parents = defaultdict(list)
    children = defaultdict(list)
    for i in selected:
        citation = hits[i]["citation"]
        path = tuple(citation.get("parent_anchors", ()))
        key = (citation["source_id"], citation["edition"], citation["authority"])
        parents[key, path + (citation["anchor"],)].append(i)
        if path:
            children[key, path].append(i)

    excluded = set()
    for key, siblings in children.items():
        if len(siblings) < 2 or len(parents[key]) != 1:
            continue
        parent = hits[parents[key][0]]["text"]
        # A child can stand alone or depend on the operative verb in its parent.
        pool = [
            dict(document_id="", title="", heading="", text=prefix + hits[i]["text"])
            for i in siblings for prefix in ("", parent + " ")
        ]
        scores = _scores(scorer, question, pool)
        # Experimental zero-logit boundary. Never remove the entire list or a
        # selected intermediate parent needed to interpret a nested provision.
        relevant = {i for i, a, b in zip(siblings, scores[::2], scores[1::2], strict=True)
                    if max(a, b) >= 0}
        if relevant:
            for i in siblings:
                child = hits[i]["citation"]
                if i not in relevant and (key[0], key[1] + (child["anchor"],)) not in children:
                    excluded.add(i)
    return _standalone(question, hits, [i for i in selected if i not in excluded], scorer)
