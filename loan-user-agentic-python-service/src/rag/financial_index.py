"""Preview, index or verify the reviewed financial edition in its own collection."""

import argparse
import json
import logging
import sys
from contextlib import nullcontext
from uuid import NAMESPACE_URL, uuid5

from . import refresh
from .chunking import ChunkingError, offline_encoder
from .financial import HOME
from .financial_chunking import build
from .indexing import _verified_ids
from .ingestion import IngestionError
from .mistral_embeddings import DIMENSIONS, PINNED_MODEL, EmbeddingError
from .qdrant import connect
from .revisions import digest
from .vector_store import CollectionSpec, VectorPoint, VectorStoreError, check_collection

# Separate export review for this exact ordered set of text AND citation metadata.
# Changing the local intake catalog does not grant permission to export new material.
REVIEWED = "a44fd0665d7dd795db0d580b965aad684aa6b8a97b34cf89659c93ff8ca48582"
FINANCIAL = CollectionSpec("loan_financial_references", DIMENSIONS, "cosine", {
    "embedding_provider": "mistral", "embedding_model": PINNED_MODEL,
    "corpus_sha256": REVIEWED, "scope": "financial-reference", "schema": "1",
})
CITATION = ("source_id", "chunk_id", "classification", "edition", "authority",
            "historical", "anchor", "parent_anchors", "url")


def reviewed_chunks(home):
    data = build(home, offline_encoder())
    try:
        saved = json.loads((home / "chunks.json").read_bytes())
    except (OSError, ValueError):
        raise IngestionError("Save the verified financial chunks before indexing") from None
    if digest(saved) != digest(data):
        raise IngestionError("Stale financial chunks. Repeat local review")
    chunks = [c for key in sorted(data["sources"]) for c in data["sources"][key]["chunks"]]
    if digest(chunks) != REVIEWED:
        raise IngestionError("Financial export requires a new source review")
    return chunks


def _points(chunks, keys, vectors):
    points = {}
    for chunk, key in zip(chunks, keys, strict=True):
        if key not in vectors:
            continue
        uid = str(uuid5(NAMESPACE_URL, "urn:loan-financial-references:" + chunk["chunk_id"]))
        payload = {name: chunk[name] for name in CITATION}
        if "page" in chunk:
            payload["page"] = chunk["page"]
        points[uid] = VectorPoint(uid, vectors[key], payload)
    return points


def _load_checkpoint(home, chunks):
    keys = [refresh._input(c) for c in chunks]
    if len(set(keys)) != len(keys):
        raise EmbeddingError("Duplicate financial input")
    path = home / "embeddings.json"
    identity = digest([FINANCIAL.name, FINANCIAL.metadata, keys])
    vectors, model, usage = refresh._checkpoint(path, identity, keys, PINNED_MODEL)
    return keys, path, identity, vectors, model, usage


def search_snapshot(home):
    """Load the reviewed text and complete pinned vectors without opening a writer."""
    chunks = reviewed_chunks(home)
    keys, _, _, vectors, _, _ = _load_checkpoint(home, chunks)
    if len(vectors) != len(keys):
        raise EmbeddingError("Financial search requires the complete local checkpoint")
    return {c["chunk_id"]: c for c in chunks}, _points(chunks, keys, vectors)


def run(*, home=HOME, apply=None, verify=False, mistral_transport=None, qdrant_transport=None):
    if verify and apply is not None:
        raise ValueError("Select one mode")
    with refresh._writer(home) if apply is not None else nullcontext():
        chunks = reviewed_chunks(home)
        keys, path, identity, vectors, model, usage = _load_checkpoint(home, chunks)
        batches = sum(1 for _ in refresh._batches(chunks, len(vectors)))
        plan = digest([identity, len(vectors), batches])
        report = dict(collection=FINANCIAL.name, model=model, chunks=len(chunks),
                      cached=len(vectors), reference_tokens=sum(c["token_count"] for c in chunks))
        if apply is None and not verify:
            return dict(report, mode="preview", plan_id=plan, embedding_requests=batches)
        if verify and batches:
            raise EmbeddingError("Verification requires a complete local checkpoint")
        if not verify and apply != plan:
            raise EmbeddingError("Plan changed. Preview the financial index again")

        with connect(spec=FINANCIAL, transport=qdrant_transport) as store:
            if store.spec != FINANCIAL:
                raise VectorStoreError("Wrong financial collection")
            check_collection(store, create=not verify)
            # An unknown remote point or missing local checkpoint must block spending.
            present = _verified_ids(store, _points(chunks, keys, vectors))
            if not verify and batches:
                _, usage = refresh._generate(path, identity, chunks, vectors, model, usage, mistral_transport)
            expected = _points(chunks, keys, vectors)
            missing = [point for uid, point in expected.items() if uid not in present]
            if missing and not verify:
                store.insert_missing(missing)
                present = _verified_ids(store, expected)
            if len(present) != len(chunks):
                raise VectorStoreError("Financial index verification incomplete")
            return dict(report, mode="verify" if verify else "apply", verified=len(present),
                        submitted=len(missing), embedding_requests=batches, total_prompt_tokens=usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", metavar="PLAN_ID")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(apply=args.apply, verify=args.verify), indent=2))
        return 0
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError) as exc:
        print(f"Financial indexing blocked. {exc}", file=sys.stderr)
    except OSError:
        print("Financial storage unavailable. Inspect checkpoints before resuming.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
