"""Recover related clauses from a verified, scope-filtered financial ranking."""

from collections import defaultdict
import re

from rank_bm25 import BM25Plus

from .hybrid_search import terms

DEPTH = 64
TOP_K = 5


def _path(citation):
    return (citation["source_id"], citation["edition"], citation["authority"],
            *citation.get("parent_anchors", ()), citation["anchor"])


def _families(hits):
    by_path = defaultdict(list)
    children = defaultdict(list)
    for i, hit in enumerate(hits):
        citation = hit["citation"]
        if citation["authority"] != "regulation":
            continue
        path = _path(citation)
        by_path[path].append(i)
        if citation.get("parent_anchors"):
            children[path[:-1]].append(i)
    # A split parent is ambiguous. Never equate commentary IDs with rule anchors.
    return {by_path[path][0]: members for path, members in children.items()
            if len(by_path[path]) == 1 and hits[by_path[path][0]]["text"].rstrip().endswith(":")}


def parent_links(hits):
    """Map list items to the unique lead-in among the actual classifier inputs."""
    return {child: parent for parent, members in _families(hits).items() for child in members}


def required_lead_ins(chunks):
    """Identify dependent lists in the reviewed corpus, before top-k truncation.

    A colon followed by semicolon-separated alternatives forms one sentence.
    Headings above a series of full definitions or nested lists are contextual.
    Flag split parents as ambiguous even if only one fragment reaches the shortlist.
    """
    by_path = defaultdict(list)
    children = defaultdict(list)
    for chunk in chunks:
        if chunk["authority"] != "regulation":
            continue
        path = _path(chunk)
        by_path[path].append(chunk)
        if chunk.get("parent_anchors"):
            children[path[:-1]].append(chunk)
    required = {}
    for path, items in children.items():
        if any(row["text"].rstrip().endswith(":") for row in items):
            continue
        if not any(re.search(r";(?:\s+(?:or|and))?\s*$", row["text"], re.I) for row in items):
            continue
        if any(row["text"].rstrip().endswith(":") for row in by_path[path]):
            required[path] = len(by_path[path])
    return required


def mark_dependencies(hits, chunks):
    """Bind dependent hits only to a unique parent from the same verified edition."""
    required = required_lead_ins(chunks)
    for hit in hits:
        citation = hit["citation"]
        count = required.get(_path(citation)[:-1])
        if count:
            citation["requires_lead_in"] = True
            if count > 1:
                citation["ambiguous_lead_in"] = True


def select(question, hits):
    """Protect the first three semantic hits and use two slots for governing context."""
    picked = list(range(min(3, len(hits))))
    families = _families(hits)
    # Prefer the most specific parent of a highly ranked child. Break ties by
    # the parent's own semantic rank, not the rank of a generic definition.
    related = [p for p, members in families.items() if any(i in picked for i in members)]
    if related:
        parent = min(related, key=lambda p: (
            -len(hits[p]["citation"]["parent_anchors"]), p))
    else:
        parent = next((i for i in picked if i in families), None)
    if parent is not None:
        if parent not in picked:
            picked.append(parent)
        members = families[parent]
        corpus = [terms(hits[i]["text"]) for i in members]
        covered = {word for i, words in zip(members, corpus) if i in picked for word in words}
        query = [word for word in dict.fromkeys(terms(question)) if word not in covered]
        if any(corpus):
            scores = BM25Plus(corpus, delta=0).get_scores(query) if query else [0] * len(members)
            # A two-item list fits in full when one of its children is present.
            for i, score in sorted(zip(members, scores), key=lambda pair: -pair[1]):
                if i not in picked and (score > 0 or len(members) == 2):
                    picked.append(i)
    picked.extend(i for i in range(min(TOP_K, len(hits))) if i not in picked)
    return [dict(hits[i], dense_rank=hits[i]["rank"], rank=rank)
            for rank, i in enumerate(picked[:TOP_K], 1)]
