"""Preview or save token-bounded VA and CFPB passages for local review only."""

import argparse
import hashlib
import json
import logging
import re
import sys
from dataclasses import asdict

from .chunking import Budget, ChunkingError, offline_encoder, split_section
from .financial import HOME, reviewed_snapshot
from .ingestion import IngestionError, publish_snapshot

BUDGET = Budget(max_tokens=384, overlap=24)
VERSION = 1


def _digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def _verified_review(home):
    try:
        saved = json.loads((home / "review.json").read_bytes())
        fingerprint = _digest(saved)
    except (OSError, ValueError, RecursionError):
        raise IngestionError("Run src.rag.financial --save before chunking") from None
    expected = reviewed_snapshot(home)
    if fingerprint != _digest(expected):
        raise IngestionError("Stale or modified review. Verify sources and rerun src.rag.financial --save")
    return expected, fingerprint


def _prefix(source, row):
    label = f'{source["identifier"]} | {source["edition"]} | {row["authority"]}'
    location = row["anchor"]
    if "page" in row:
        location += f' | PDF page {row["page"]}'
    return f'{label}\n{location} | {row["heading"]}\n'


def _spans(row, prefix, encoder, budget):
    text = row["text"]
    starts = [0]
    # Keep VA items and their parenthesized subclauses together when they fit.
    # Avoid splitting a short page or crossing into a different page or clause.
    if "page" in row and len(encoder.encode_ordinary(prefix + text)) + budget.reserved > budget.max_tokens:
        starts.extend(m.start() for m in re.finditer(r"(?m)^(?:\d+|[a-z])\.\s+", text) if m.start())
        if len(starts) > 1 and "\n" not in text[:starts[1]].rstrip():
            starts.pop(1)  # Retain a single introductory heading with its first item.
    for start, end in zip(starts, starts[1:] + [len(text)]):
        for span in split_section(text[start:end], prefix, "section_aware", budget, encoder):
            if span["boundary"] == "section_end" and end < len(text):
                span["boundary"] = "item_end"
            yield {**span, "start": start + span["start"], "end": start + span["end"]}


def _chunks(source, encoder, budget):
    rules = {r["anchor"] for r in source["passages"] if r["authority"] == "regulation"}
    for row in source["passages"]:
        prefix = _prefix(source, row)
        metadata = {k: v for k, v in row.items() if k != "text"}
        # Interpretation labels are opaque. Their numeric IDs need not correspond to a rule.
        parents = []
        if row["authority"] == "regulation":
            parts = row["anchor"].split("-")
            parents = ["-".join(parts[:i]) for i in range(1, len(parts))]
            if not rules.issuperset(parents):
                raise ChunkingError("Missing regulatory parent paragraph")
        for span in _spans(row, prefix, encoder, budget):
            chunk = {
                "source_id": source["identifier"], "edition": source["edition"],
                "classification": source["classification"], "permitted_uses": source["permitted_uses"],
                "historical": source["historical"], "parent_anchors": parents,
                **metadata, "prefix": prefix, **span,
            }
            yield {"chunk_id": _digest([VERSION, chunk]), **chunk}


def build(home, encoder, budget=BUDGET):
    review, fingerprint = _verified_review(home)
    sources = {}
    ids = set()
    for key, source in review["sources"].items():
        chunks = list(_chunks(source, encoder, budget))
        for chunk in chunks:
            if chunk["chunk_id"] in ids:
                raise ChunkingError("Duplicate financial chunk")
            ids.add(chunk["chunk_id"])
        sources[key] = {k: v for k, v in source.items() if k != "passages"}
        sources[key].update(passage_count=len(source["passages"]), chunks=chunks)
    return {
        "status": "review_only", "review_sha256": fingerprint, "chunking_version": VERSION,
        "encoding": encoder.name, "budget": asdict(budget), "sources": sources,
    }


def run(home=HOME, *, save=False):
    target = home / "chunks.json"
    try:
        data = build(home, offline_encoder())
    except (IngestionError, ChunkingError):
        if save:
            publish_snapshot(target, {"status": "unavailable"})
        raise
    if save:
        publish_snapshot(target, data)
    groups = data["sources"]
    largest = max(c["token_count"] for s in groups.values() for c in s["chunks"])
    return {
        "mode": "save" if save else "preview",
        "passages": sum(s["passage_count"] for s in groups.values()),
        "chunks": {key: len(s["chunks"]) for key, s in groups.items()},
        "total_chunks": sum(len(s["chunks"]) for s in groups.values()),
        "max_tokens_with_reserve": largest + BUDGET.reserved,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--save", action="store_true", help="Write var/financial/chunks.json")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(save=parser.parse_args().save), indent=2))
        return 0
    except (IngestionError, ChunkingError) as exc:
        print(f"Financial chunking blocked. {exc}", file=sys.stderr)
    except OSError:
        print("Local storage error. Treat prior financial chunks as stale.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
