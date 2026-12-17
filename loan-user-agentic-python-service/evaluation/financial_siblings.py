"""Optional local second opinion for overinclusive lists of regulatory citations."""

import math
from collections import defaultdict


def review(question, hits, selected, scorer):
    """Only compare selected children with the same unambiguous selected parent."""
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
        scores = scorer(question, pool)
        if len(scores) != len(pool) or not all(math.isfinite(v) for v in scores):
            raise ValueError("Invalid local citation scores")
        # Experimental zero-logit boundary. Never remove the entire list or a
        # selected intermediate parent needed to interpret a nested provision.
        relevant = {i for i, a, b in zip(siblings, scores[::2], scores[1::2], strict=True)
                    if max(a, b) >= 0}
        if relevant:
            for i in siblings:
                child = hits[i]["citation"]
                if i not in relevant and (key[0], key[1] + (child["anchor"],)) not in children:
                    excluded.add(i)
    return [i for i in selected if i not in excluded]
