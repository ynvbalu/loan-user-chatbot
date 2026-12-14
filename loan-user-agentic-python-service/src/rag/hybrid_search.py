"""Search local passages with BM25. Add --live for dense search and reciprocal rank fusion."""

import argparse
import json
import logging
import re
import sys

from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda
from rank_bm25 import BM25Plus

from . import search
from .chunking import ChunkingError
from .ingestion import IngestionError
from .metadata_filters import Filters, add_arguments, from_args, narrow
from .mistral_embeddings import EmbeddingError
from .vector_store import VectorStoreError

DEPTH = 20
RRF_C = 60
# Keep negation and quantities. Preserve identifiers such as LOAN-POL-001 as one term.
_STOP = frozenset(
    "a an and are as at be by can do does for from how i in is it of on or "
    "the to was what when where which who with".split()
)
_TOKEN = re.compile(r"[^\W_]+(?:-[^\W_]+)+|\d+(?:,\d{3})*(?:\.\d+)?|[^\W_]+")


def terms(text: str) -> list[str]:
    return [term.replace(",", "") for term in _TOKEN.findall(text.casefold()) if term not in _STOP]


def bm25(question: str, chunks: list[dict], *, limit: int = DEPTH) -> list[dict]:
    """Compute term frequencies only within the already filtered corpus."""
    query = list(dict.fromkeys(terms(question)))
    if not query or not chunks:
        return []
    corpus = [terms(" ".join(c[key] for key in ("document_id", "title", "heading", "text")))
              for c in chunks]
    # Positive IDF even in a one-passage scope. Zero delta gives nonmatches zero score.
    scores = BM25Plus(corpus, delta=0.0).get_scores(query)
    matches = [(c, float(s)) for c, s in zip(chunks, scores, strict=True) if s > 0]
    matches.sort(key=lambda item: (-item[1], item[0]["chunk_id"]))
    return [{"rank": rank, "bm25_score": score, **search.passage(chunk)}
            for rank, (chunk, score) in enumerate(matches[:limit], 1)]


def fuse(dense: list[dict], lexical: list[dict]) -> list[dict]:
    """Fuse the two measured rankings without rerunning a search or sharing body text."""
    def cached(rows):
        docs = [Document(page_content="", metadata={"chunk_id": row["chunk_id"]}) for row in rows]
        return RunnableLambda(lambda _: docs)

    ensemble = EnsembleRetriever(
        retrievers=[cached(dense), cached(lexical)], weights=[0.5, 0.5], c=RRF_C, id_key="chunk_id",
    )
    dense_by_id = {row["chunk_id"]: row for row in dense}
    lexical_by_id = {row["chunk_id"]: row for row in lexical}
    fused = []
    for rank, doc in enumerate(ensemble.invoke(""), 1):
        key = doc.metadata["chunk_id"]
        left, right = dense_by_id.get(key, {}), lexical_by_id.get(key, {})
        fused.append({
            **search.passage(left or right), "rank": rank,
            "dense_rank": left.get("rank"), "bm25_rank": right.get("rank"),
        })
    return fused


def run(question: str, *, as_of: str | None = None, live: bool = False, filters: Filters = Filters(),
        include_pool: bool = False, mistral_transport=None, qdrant_transport=None) -> dict:
    scope = search.prepare_scope(question, as_of)
    allowed, details = narrow(scope.points, filters, question, scope.when, live=live)
    chunks = [scope.chunks[point.payload["chunk_id"]] for point in allowed.values()]
    lexical = bm25(question, chunks)
    report = {
        "mode": "live" if live else "offline", "as_of": scope.when, "eligible": len(chunks),
        "filters": details, "candidate_limit": DEPTH, "limit": search.TOP_K,
        "embedding_requests": 0, "embedding_prompt_tokens": None,
        "candidate_counts": {"bm25": len(lexical)},
        "results": {"bm25": lexical[:search.TOP_K]},
    }
    if not live:
        return report
    dense = []
    if allowed:
        rankings, tokens = search.dense_rankings(
            question, scope, {"dense": allowed}, DEPTH,
            mistral_transport=mistral_transport, qdrant_transport=qdrant_transport,
        )
        dense = rankings["dense"]
        report.update(embedding_requests=1, embedding_prompt_tokens=tokens)
    fused = fuse(dense, lexical)
    report["candidate_counts"].update(dense=len(dense), union=len(fused))
    if include_pool:
        report["pool"] = fused
    report["results"].update(dense=dense[:search.TOP_K], rrf=fused[:search.TOP_K])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("question", help="Use only synthetic policy questions")
    parser.add_argument("--as-of", help="Use policies effective on YYYY-MM-DD")
    add_arguments(parser)
    parser.add_argument("--live", action="store_true", help="Embed the question and query Qdrant once")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(args.question, as_of=args.as_of, live=args.live, filters=from_args(args)), indent=2))
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError) as exc:
        print(f"Hybrid search unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Cannot read local policy files.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
