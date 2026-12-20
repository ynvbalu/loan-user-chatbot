"""Experimental windows over the verified financial snapshot, with stable span scoring."""
import re
from collections import defaultdict

import numpy as np

from evaluation.financial_holdout import VA
from evaluation.financial_validation import location
from src.rag.chunking import Budget, split_section
from src.rag.revisions import digest

BUDGET = Budget(max_tokens=128, overlap=24, reserved=0)
# Include the governing condition and answer. Omit the city list, subsequent tasks
# and post-audit process that share these PDF passages but answer other questions.
VA_END = {VA + "2.06/19/1811": 2019, VA + "2.06/19/2164": 2295, VA + "2.05/17/0": 143}


def origin(chunk):
    return tuple(chunk.get(k) for k in ("source_id", "edition", "authority", "anchor", "page"))


def passages(chunks):
    """Undo the old windows without crossing anchors or reading unverified text."""
    groups = defaultdict(list)
    for chunk in chunks:
        groups[origin(chunk)].append(chunk)
    for group in groups.values():
        text = ""
        for chunk in sorted(group, key=lambda c: c["start"]):
            a, b = chunk["start"], chunk["end"]
            if not (0 <= a <= len(text) < b and b - a == len(chunk["text"])
                    and chunk["text"].startswith(text[a:]) and chunk["prefix"] == group[0]["prefix"]):
                raise ValueError("Inconsistent reviewed offsets")
            text = text[:a] + chunk["text"]
        yield {**group[0], "start": 0, "end": len(text), "text": text}


def units(text):
    """Keep numbered list markers, initials and decimal section numbers intact."""
    starts = [0]
    for match in re.finditer(r"(?<=[.!?])\s+(?=\S)|\n+(?=(?:\([a-z]\)|[a-z0-9]+\.)\s)", text):
        if not re.search(r"(?:^|\s)(?:\d+|[a-zA-Z]|St|U\.S)\.$", text[:match.start()]):
            starts.append(match.end())
    return [(a, text[a:b].strip()) for a, b in zip(starts, starts[1:] + [len(text)])]


def unit_inputs(rows, encoder):
    for row in rows:
        if len(encoder.encode_ordinary(row["text"])) > BUDGET.max_tokens:
            for _, sentence in units(row["text"]):
                yield sentence


def normalize(vectors):
    matrix = np.asarray(vectors, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms)) or np.any(norms == 0):
        raise ValueError("Invalid embedding norm")
    return matrix / norms


def changes(text, vectors):
    parts = units(text)
    matrix = normalize([vectors[s] for _, s in parts])
    return {parts[i][0]: float(1 - matrix[i - 1] @ matrix[i]) for i in range(1, len(parts))}


def windows(row, encoder, vectors=None, budget=BUDGET):
    """Both arms use the same hard body cap, overlap and exact source offsets."""
    text = row["text"]
    cuts = {}
    if vectors is not None and len(encoder.encode_ordinary(text)) > budget.max_tokens:
        cuts = changes(text, vectors)
    start = overlap = 0
    while start < len(text):
        fixed = next(split_section(text[start:], "", "fixed", budget, encoder))
        end = start + fixed["end"]
        boundary = "end" if end == len(text) else "fixed"
        if cuts and end < len(text):
            candidates = [i for i in cuts if start < i <= end
                          and budget.max_tokens / 2 <= len(encoder.encode_ordinary(text[start:i]))
                          <= budget.max_tokens]
            if candidates:
                end = max(candidates, key=lambda i: (cuts[i], i))
                boundary = "semantic"
        body = text[start:end]
        yield dict(row, chunk_id=digest([origin(row), start, end, body]), start=start, end=end,
                   text=body, token_count=len(encoder.encode_ordinary(body)), boundary=boundary,
                   overlap_tokens=overlap)
        if end == len(text):
            break
        _, offsets = encoder.decode_with_offsets(encoder.encode_ordinary(body))
        next_start = end
        for offset in offsets[-budget.overlap:] if budget.overlap else ():
            if offset > 0 and len(encoder.encode_ordinary(body[offset:])) <= budget.overlap:
                next_start = start + offset
                break
        overlap = len(encoder.encode_ordinary(text[next_start:end]))
        start = next_start


def targets(chunks):
    labels = {}
    for chunk in chunks:
        key = location(chunk)
        end = VA_END.get(key, chunk["end"])
        if not chunk["start"] < end <= chunk["end"]:
            raise ValueError("Invalid reference span")
        labels[key] = (origin(chunk), chunk["start"], end)
    return labels


def coverage(required, labels, chunks):
    """One chunk may cover several facts. A gap between chunks cannot count."""
    covered, useful = [], set()
    for key in required:
        source, start, end = labels[key]
        through = start
        for i, chunk in sorted(enumerate(chunks), key=lambda pair: pair[1]["start"]):
            if origin(chunk) != source or chunk["end"] <= start or chunk["start"] >= end:
                continue
            useful.add(i)
            if chunk["start"] <= through:
                through = max(through, chunk["end"])
        if through >= end:
            covered.append(key)
    return covered, len(chunks) - len(useful)
