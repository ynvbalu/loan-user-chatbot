"""Preview a policy search or use --live for one billed query embedding and a read-only search."""

import argparse
import json
import logging
import math
import sys
from dataclasses import dataclass
from datetime import date
from time import monotonic

import httpx

from src.core import retrieval_details
from src.core.prompt_loader import PromptConfigError
from src.core.turn_deadline import remaining

from . import chat, query_rewrite, revisions
from .chunking import ChunkingError
from .embeddings import embedding_key, load_corpus
from .indexing import policy_points, unit_direction
from .ingestion import IngestionError
from .metadata_filters import Filters, add_arguments, from_args, narrow
from .mistral_embeddings import MAX_INPUT_BYTES, EmbeddingError, embed_batch
from .qdrant import connect
from .strategy import SearchStrategy, StrategyUnavailable
from .vector_store import SearchStore, VectorPoint, VectorStoreError, check_collection

TOP_K = 5
# Only cosine scores from the current Mistral corpus use this floor.
MIN_SCORE = 0.70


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


@dataclass(frozen=True, repr=False)
class SearchScope:
    when: str
    model: str
    collection_size: int
    points: dict[str, VectorPoint]
    chunks: dict[str, dict]
    revision: str | None = None
    manifest_revision: str | None = None


def prepare_scope(question: str, as_of: str | None) -> SearchScope:
    """Resolve visibility and effective dates once for every ranking method."""
    if not isinstance(question, str) or not question.strip() or len(question.encode()) > MAX_INPUT_BYTES:
        raise EmbeddingError(f"Provide a nonblank question of at most {MAX_INPUT_BYTES} UTF-8 bytes")
    revision = revisions.active_revision(revisions.HOME)
    if revision:
        directory = revisions.folder(revisions.HOME, revision)
        bundle, chunks = load_corpus(directory / "embeddings.json", chunks_path=directory / "chunks.json")
        revisions.verify_bundle(directory, revision, bundle)
    else:
        bundle, chunks = load_corpus()
    reference = bundle["manifest"]["as_of"]
    when = _effective_date(as_of, reference)
    points = policy_points(bundle)
    allowed = {key: p for key, p in points.items() if _eligible(p.payload, when, reference)}
    ids = {p.payload["chunk_id"] for p in allowed.values()}
    local = {c["chunk_id"]: c for c in chunks if c["chunk_id"] in ids}
    return SearchScope(when, bundle["returned_model"], len(points), allowed, local, revision,
                       revisions.digest(bundle["manifest"]))


def passage(chunk: dict) -> dict:
    return {key: chunk[key] for key in (
        "chunk_id", "document_id", "title", "version", "department", "status", "section", "heading",
        "page", "path", "effective_from", "effective_until", "text",
    )}


def verified_rank(store: SearchStore, vector: list[float], allowed: dict[str, VectorPoint],
                  chunks: dict[str, dict], limit: int, *, render=passage) -> list[dict]:
    """Verify remote matches and render only trusted local passages."""
    direction = unit_direction(vector)
    remaining()
    hits = store.search(vector, list(allowed), limit)
    if len(hits) != min(limit, len(allowed)):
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
        ranked.append({"rank": rank, "score": hit.score, **render(chunk)})
    return ranked


def dense_rankings(question: str, scope: SearchScope, groups: dict[str, dict[str, VectorPoint]],
                   limit: int, *, mistral_transport=None, qdrant_transport=None) -> tuple[dict, int | None]:
    """Embed once and verify each Qdrant result against the same trusted corpus."""
    with connect(transport=qdrant_transport, spec=revisions.collection(scope.revision)) as store:
        info = check_collection(store)
        if info.points is not None and info.points < scope.collection_size:
            raise VectorStoreError("Policy collection appears incomplete. Verify the index")
        with httpx.Client(transport=mistral_transport, trust_env=False) as client:
            key = embedding_key()
            # The turn may have closed during collection inspection or client setup.
            remaining()
            batch = embed_batch(client, key, [question.strip()], model=scope.model)
        rankings = {name: verified_rank(store, batch.vectors[0], allowed, scope.chunks, limit)
                    for name, allowed in groups.items()}
    return rankings, batch.prompt_tokens


def rank_groups(question: str, scope: SearchScope, groups: dict[str, dict[str, VectorPoint]],
                strategy: SearchStrategy, *, embedding_query: str | None = None,
                **transports) -> tuple[dict, int | None]:
    """Use expanded wording only for the shared embedding, never for BM25 or MiniLM."""
    started = monotonic()
    remaining()
    strategy = SearchStrategy(strategy)
    if embedding_query is None:
        embedding_query = question
    if strategy == SearchStrategy.SEMANTIC:
        rankings, tokens = dense_rankings(embedding_query, scope, groups, TOP_K, **transports)
        if len(groups) == 1:
            retrieval_details.policy_ranking(scope, strategy, next(iter(rankings.values())), started)
        return rankings, tokens

    from . import hybrid_search, minilm

    scorer = minilm.load_scorer() if strategy == SearchStrategy.HYBRID_RERANKED else None
    dense, tokens = {}, None
    if strategy != SearchStrategy.KEYWORD:
        remaining()
        dense, tokens = dense_rankings(embedding_query, scope, groups, hybrid_search.DEPTH, **transports)
    rankings = {}
    for name, allowed in groups.items():
        remaining()
        chunks = [scope.chunks[point.payload["chunk_id"]] for point in allowed.values()]
        hits = hybrid_search.bm25(question, chunks)
        if strategy != SearchStrategy.KEYWORD:
            # A BM25 match can still qualify independently of its vector similarity.
            vectors = [row for row in dense[name] if row["score"] >= MIN_SCORE]
            hits = hybrid_search.fuse(vectors, hits)
        previous = None
        if scorer is not None and hits:
            if retrieval_details.current.get() and len(groups) == 1:
                previous = {hit["chunk_id"]: rank for rank, hit in enumerate(hits, 1)}
            remaining()
            try:
                hits = minilm.rerank(question, hits, scorer)
            except TimeoutError:
                raise
            except Exception as exc:
                raise StrategyUnavailable("Local reranking failed") from exc
        remaining()
        if len(groups) == 1:
            retrieval_details.policy_ranking(scope, strategy, hits, started, previous)
        rankings[name] = hits[:TOP_K]
    return rankings, tokens


def run_variants(question: str, variants: dict[str, Filters], *, as_of: str | None = None,
                 live: bool = False, mistral_transport=None, qdrant_transport=None,
                 strategy: SearchStrategy = SearchStrategy.SEMANTIC,
                 rewriter: query_rewrite.Rewriter | None = None) -> dict:
    """Share the dated scope and one query embedding across retrieval comparisons."""
    if rewriter is not None and len(variants) != 1:
        raise ValueError("Query rewriting requires a single filtered scope")
    strategy = SearchStrategy(strategy)
    remaining()
    scope = prepare_scope(question, as_of)
    report = {
        "mode": "live" if live else "preview", "as_of": scope.when, "scope_size": len(scope.points),
        "model": None if strategy == SearchStrategy.KEYWORD else scope.model,
        "strategy": strategy.value, "limit": TOP_K, "requests_to_mistral": 0,
        "prompt_tokens": None, "variants": {},
    }
    groups = {}
    for name, options in variants.items():
        allowed, details = narrow(scope.points, options, question, scope.when, live=live)
        report["variants"][name] = {"eligible": len(allowed), "filters": details, "results": []}
        if allowed:
            groups[name] = allowed
    if not live or not groups:
        if rewriter is not None:
            status = "preview" if not live else "empty_scope"
            report["rewrite"] = {"status": status, "requests": 0, "tokens": None}
        return report

    embedding_query = question
    if rewriter is not None:
        # Each heading must be visible after every explicit and inferred filter.
        allowed = next(iter(groups.values()))
        chunks = (scope.chunks[p.payload["chunk_id"]] for p in allowed.values())
        headings = ((chunk["title"], chunk["heading"]) for chunk in chunks)
        embedding_query, report["rewrite"] = rewriter(question, scope.when, headings)
        if embedding_query is None:
            return report

    rankings, tokens = rank_groups(question, scope, groups, strategy, embedding_query=embedding_query,
                                  mistral_transport=mistral_transport, qdrant_transport=qdrant_transport)
    if strategy != SearchStrategy.KEYWORD:
        report.update(requests_to_mistral=1, prompt_tokens=tokens)
    for name, hits in rankings.items():
        report["variants"][name]["results"] = hits
    return report


def run(question: str, *, as_of: str | None = None, live: bool = False, filters: Filters = Filters(),
        strategy: SearchStrategy = SearchStrategy.SEMANTIC,
        mistral_transport=None, qdrant_transport=None, rewriter: query_rewrite.Rewriter | None = None) -> dict:
    report = run_variants(question, {"search": filters}, as_of=as_of, live=live, strategy=strategy,
                          mistral_transport=mistral_transport, qdrant_transport=qdrant_transport, rewriter=rewriter)
    report.update(report.pop("variants")["search"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("question", help="Use only synthetic policy questions")
    parser.add_argument("--as-of", help="Policy date YYYY-MM-DD, defaults to the library reference date")
    query_rewrite.add_argument(parser)
    add_arguments(parser)
    parser.add_argument("--live", action="store_true", help="Send the question to Mistral and search Qdrant")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        rewriter = None
        if args.rewrite_query:
            model, budget = chat.client() if args.live else (None, None)
            rewriter = query_rewrite.bind(model, budget)
        print(json.dumps(run(args.question, as_of=args.as_of, live=args.live, filters=from_args(args),
                             rewriter=rewriter), indent=2))
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError, PromptConfigError, chat.AnswerError) as exc:
        print(f"Policy search unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Cannot read the local policy files.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
