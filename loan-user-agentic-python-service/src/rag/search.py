"""Preview a policy search or use --live for one billed query embedding and a read-only search."""

import argparse
import json
import logging
import math
import sys
from datetime import date

import httpx

from .chunking import ChunkingError
from .embeddings import embedding_key, load_corpus
from .indexing import policy_points, unit_direction
from .ingestion import IngestionError
from .mistral_embeddings import MAX_INPUT_BYTES, EmbeddingError, embed_batch
from .qdrant import connect
from .vector_store import SearchStore, VectorPoint, VectorStoreError, check_collection

TOP_K = 5


def _effective_date(as_of: str | None, reference: str) -> str:
    if as_of is None:
        return reference
    try:
        if date.fromisoformat(as_of).isoformat() != as_of or as_of > reference:
            raise ValueError
    except (ValueError, TypeError):
        raise VectorStoreError("Use YYYY-MM-DD on or before the library reference date") from None
    return as_of


def _eligible(metadata: dict, when: str, reference: str) -> bool:
    # Manifest dates are canonical ISO strings. The end of an interval is exclusive.
    end = metadata["effective_until"]
    return (
        metadata["classification"] == "public-training"
        and (when < reference or metadata["status"] == "active")
        and metadata["effective_from"] <= when
        and (end is None or when < end)
    )


def _rank(store: SearchStore, vector: list[float], allowed: dict[str, VectorPoint],
          chunks: dict[str, dict]) -> list[dict]:
    direction = unit_direction(vector)
    hits = store.search(vector, list(allowed), TOP_K)
    if len(hits) != min(TOP_K, len(allowed)):
        raise VectorStoreError("Incomplete search results. Verify the policy index")
    ranked = []
    seen = set()
    previous = math.inf
    for rank, hit in enumerate(hits, 1):
        expected = allowed.get(hit.id)
        if expected is None or hit.id in seen or hit.payload != expected.payload:
            raise VectorStoreError("Unexpected, duplicate or stale policy match")
        seen.add(hit.id)
        # Check the returned cosine against the local bundle, allowing float32 rounding.
        if not -1.00001 <= hit.score <= 1.00001 or hit.score > previous:
            raise VectorStoreError("Invalid similarity score or result order")
        cosine = math.fsum(x * y for x, y in zip(direction, unit_direction(expected.vector)))
        if not math.isclose(hit.score, cosine, abs_tol=1e-5):
            raise VectorStoreError("Similarity score differs from the local embedding")
        previous = hit.score
        chunk = chunks[expected.payload["chunk_id"]]
        ranked.append({
            "rank": rank, "score": hit.score,
            **{key: chunk[key] for key in (
                "chunk_id", "document_id", "title", "version", "status", "section", "heading",
                "page", "path", "effective_from", "effective_until", "text",
            )},
        })
    return ranked


def run(question: str, *, as_of: str | None = None, live: bool = False,
        mistral_transport=None, qdrant_transport=None) -> dict:
    """Only an explicit date selects historical material. Never derive access from the question."""
    if not isinstance(question, str) or not question.strip() or len(question.encode()) > MAX_INPUT_BYTES:
        raise EmbeddingError(f"Provide a nonblank question of at most {MAX_INPUT_BYTES} UTF-8 bytes")
    bundle, chunks = load_corpus()
    reference = bundle["manifest"]["as_of"]
    when = _effective_date(as_of, reference)
    points = policy_points(bundle)
    allowed = {key: p for key, p in points.items() if _eligible(p.payload, when, reference)}
    report = {
        "mode": "live" if live else "preview", "as_of": when, "eligible": len(allowed),
        "model": bundle["returned_model"], "limit": TOP_K, "requests_to_mistral": 0,
        "prompt_tokens": None, "results": [],
    }
    if not live or not allowed:
        return report

    with connect(transport=qdrant_transport) as store:
        info = check_collection(store)
        if info.points is not None and info.points < len(points):
            raise VectorStoreError("Policy collection appears incomplete. Verify the index")
        with httpx.Client(transport=mistral_transport, trust_env=False) as client:
            batch = embed_batch(client, embedding_key(), [question.strip()])
        if batch.model != bundle["returned_model"]:
            raise EmbeddingError("Query and policy embedding models differ")
        report.update(requests_to_mistral=1, prompt_tokens=batch.prompt_tokens)
        report["results"] = _rank(store, batch.vectors[0], allowed, {c["chunk_id"]: c for c in chunks})
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("question", help="Use only synthetic policy questions")
    parser.add_argument("--as-of", help="Policy date YYYY-MM-DD, defaults to the library reference date")
    parser.add_argument("--live", action="store_true", help="Send the question to Mistral and search Qdrant")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(args.question, as_of=args.as_of, live=args.live), indent=2))
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError) as exc:
        print(f"Policy search unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Cannot read the local policy files.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
