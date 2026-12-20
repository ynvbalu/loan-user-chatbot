"""Preview a financial scope or use --live for one embedding and read-only search."""

import argparse
import json
import logging
import sys
from datetime import date

import httpx

from src.core.turn_deadline import remaining

from .chunking import ChunkingError
from .embeddings import embedding_key
from .financial import CATALOG, HOME
from .financial_clauses import DEPTH, mark_dependencies, select
from .financial_index import CITATION, FINANCIAL, REVIEWED, search_snapshot
from .strategy import SearchStrategy
from .ingestion import IngestionError
from .mistral_embeddings import MAX_INPUT_BYTES, PINNED_MODEL, EmbeddingError, embed_batch
from .qdrant import connect
from .search import verified_rank
from .vector_store import VectorStoreError, check_collection

SOURCES = {s.identifier: s for s in CATALOG}
ISSUERS = sorted({s.issuer for s in CATALOG})
AUTHORITIES = ("historical_manual", "regulation", "official_interpretation")


def _passage(chunk):
    source = SOURCES[chunk["source_id"]]
    citation = {field: chunk[field] for field in CITATION}
    citation.update(issuer=source.issuer, title=source.title, heading=chunk["heading"])
    if "page" in chunk:
        citation["page"] = chunk["page"]
        citation["start"] = chunk.get("start", 0)
    return {"citation": citation, "text": chunk["text"]}


def run(question: str, *, issuer: str, source_id=None, edition=None, authority=None,
        live=False, home=HOME, mistral_transport=None, qdrant_transport=None):
    """Return candidates for inspection only. Never infer legal applicability or loan actions."""
    remaining()
    if not isinstance(question, str) or not question.strip() or len(question.encode()) > MAX_INPUT_BYTES:
        raise EmbeddingError(f"Provide a nonblank question of at most {MAX_INPUT_BYTES} UTF-8 bytes")
    if issuer not in ISSUERS or (source_id is not None and source_id not in SOURCES):
        raise IngestionError("Unknown financial issuer or source")
    if authority is not None and authority not in AUTHORITIES:
        raise IngestionError("Unknown financial authority")
    if edition is not None:
        try:
            if date.fromisoformat(edition).isoformat() != edition:
                raise ValueError
        except (TypeError, ValueError):
            raise IngestionError("Use an exact YYYY-MM-DD edition") from None

    chunks, points = search_snapshot(home)
    filters = {"source_id": source_id, "edition": edition, "authority": authority}
    allowed = {
        uid: point for uid, point in points.items()
        if SOURCES[point.payload["source_id"]].issuer == issuer
        and all(value is None or point.payload[key] == value for key, value in filters.items())
    }
    report = dict(collection=FINANCIAL.name, issuer=issuer, **filters, eligible=len(allowed),
                  status="preview" if allowed else "empty_scope", candidates=[])
    if not live or not allowed:
        return report

    from time import monotonic
    from src.core import retrieval_details

    remaining()
    started = monotonic()
    with connect(spec=FINANCIAL, transport=qdrant_transport) as store:
        if store.spec != FINANCIAL or check_collection(store).points != len(points):
            raise VectorStoreError("Unexpected financial collection or size. Verify the index")
        with httpx.Client(transport=mistral_transport, trust_env=False) as client:
            key = embedding_key()
            remaining()
            batch = embed_batch(client, key, [question.strip()], model=PINNED_MODEL)
        ranked = verified_rank(store, batch.vectors[0], allowed, chunks, DEPTH, render=_passage)
        count = len(ranked)
        ranked = select(question, ranked)
        mark_dependencies(ranked, chunks.values())
    remaining()
    if ranked and (trace := retrieval_details.current.get()):
        trace.record(scope=authority, strategy=SearchStrategy.SEMANTIC, revision=REVIEWED,
                     as_of=ranked[0]["citation"]["edition"], model=PINNED_MODEL,
                     candidates=count, hits=ranked, since=started)
    return dict(report, status="candidates", candidates=ranked, prompt_tokens=batch.prompt_tokens)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("question")
    parser.add_argument("--issuer", choices=ISSUERS, required=True)
    parser.add_argument("--source-id", choices=sorted(SOURCES))
    parser.add_argument("--edition", help="Exact edition date in YYYY-MM-DD format")
    parser.add_argument("--authority", choices=AUTHORITIES)
    parser.add_argument("--live", action="store_true", help="Request one paid query embedding")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(**vars(parser.parse_args())), indent=2))
        return 0
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError) as exc:
        print(f"Financial search blocked. {exc}", file=sys.stderr)
    except OSError:
        print("Financial search unavailable. Check local files and deadlines.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
