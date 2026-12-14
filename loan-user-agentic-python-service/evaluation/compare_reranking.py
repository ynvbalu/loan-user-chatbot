"""Replay synthetic rankings locally. Only --live fills missing dense rankings."""

import argparse
import hashlib
import json
import logging
import math
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from evaluation.compare_filters import score
from evaluation.compare_hybrid import CASES, ROOT
from evaluation.minilm import MiniLM, rerank
from evaluation.rule_ranking import prioritize
from src.rag import hybrid_search as hybrid
from src.rag import search
from src.rag.ingestion import LIBRARY
from src.rag.manifest import read_manifest

CACHE = ROOT.parent / "var" / "rrf"
DEPTHS = (hybrid.DEPTH, 40, 80)


def dense_order(case: dict, scope: search.SearchScope, path: Path, *,
                live: bool) -> tuple[list[dict], bool, int | None]:
    """Cache only ranking IDs and usage for the benchmark. Rejoin against the verified dated scope."""
    identity = [case, scope.when, scope.model, sorted(scope.points)]
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    if not scope.points or len(scope.points) > 200:
        raise ValueError("Expected a small nonempty training corpus")
    requested = False
    if path.exists():
        data = json.loads(path.read_bytes())
    elif live:
        path.parent.mkdir(parents=True, exist_ok=True)
        rankings, tokens = search.dense_rankings(
            case["question"], scope, {"dense": scope.points}, len(scope.points),
        )
        data = {"fingerprint": fingerprint, "tokens": tokens,
                "ids": [hit["chunk_id"] for hit in rankings["dense"]]}
        with path.open("x", encoding="utf-8") as stream:
            json.dump(data, stream)
        requested = True
    else:
        raise FileNotFoundError("Missing evaluation cache")
    ids = data["ids"]
    if (data["fingerprint"] != fingerprint or not isinstance(ids, list)
            or len(ids) != len(scope.chunks) or set(ids) != set(scope.chunks)):
        raise ValueError("Stale or invalid evaluation cache")
    hits = [dict(search.passage(scope.chunks[i]), rank=n) for n, i in enumerate(ids, 1)]
    return hits, requested, data["tokens"]


def evaluate(question: str, dense: list[dict], lexical: list[dict], refs: list[dict], scorer,
             sources: dict, openings: set[str]) -> dict:
    row = {"dense_ranks": score(dense, refs)["ranks"], "bm25_ranks": score(lexical, refs)["ranks"],
           "depths": {}}
    for depth in DEPTHS:
        pool = hybrid.fuse(dense[:depth], lexical[:depth])
        start = perf_counter()
        ranked = rerank(question, pool, scorer)
        elapsed = (perf_counter() - start) * 1000
        entry = {"candidates": len(pool), "pool_ranks": score(pool, refs)["ranks"],
                 "minilm_ranks": score(ranked, refs)["ranks"], "rerank_ms": round(elapsed, 2)}
        start = perf_counter()
        rules = prioritize(ranked, sources, openings)
        entry["selection_ms"] = round((perf_counter() - start) * 1000, 3)
        entry["rule_ranks"] = score(rules, refs)["ranks"]
        for name, hits in (("rrf", pool), ("minilm", ranked), ("rules", rules)):
            top = hits[:search.TOP_K]
            entry[name] = {**score(top, refs), "chunk_ids": [h["chunk_id"] for h in top]}
        row["depths"][depth] = entry
    return row


def summarize(rows: dict, depth: int) -> dict:
    entries = [row["depths"][depth] for row in rows.values()]
    times = sorted(e["rerank_ms"] for e in entries)
    sizes = [e["candidates"] for e in entries]
    found = [sum(rank is not None for rank in e["pool_ranks"]) for e in entries]
    totals = [len(e["pool_ranks"]) for e in entries]
    return {
        "candidates": [min(sizes), max(sizes)], "required": sum(totals),
        "in_pool": sum(found), "mean_coverage": mean(n / k for n, k in zip(found, totals, strict=True)),
        "rerank_ms": {"median": median(times), "p95": times[math.ceil(.95 * len(times)) - 1]},
        **{name: {"found": sum(e[name]["found"] for e in entries),
                  "mean_recall_at_5": mean(e[name]["recall_at_5"] for e in entries)}
           for name in ("rrf", "minilm", "rules")},
        "median_selection_ms": median(e["selection_ms"] for e in entries),
    }


def compare(*, live: bool = False, paraphrases: bool = False) -> dict:
    questions = {q["id"]: q for q in json.loads((ROOT / "questions.json").read_bytes())}
    labels = json.loads((ROOT / "expected_evidence.json").read_bytes())
    if any(key not in questions or not labels[key]["evidence"] for key in CASES):
        raise ValueError("Missing evaluation fixtures")
    cache = CACHE
    if paraphrases:
        wording = json.loads((ROOT / "paraphrases.json").read_bytes())
        if set(wording) != set(CASES) or any(
            not isinstance(text, str) or not text.strip() or text == questions[key]["question"]
            for key, text in wording.items()
        ):
            raise ValueError("Invalid paraphrase fixtures")
        for key, text in wording.items():
            questions[key]["question"] = text
        cache = CACHE / "paraphrases"
    sources = {(s.document_id, s.version): s for s in read_manifest(LIBRARY).documents}
    start = perf_counter()
    scorer = MiniLM()
    load_ms = round((perf_counter() - start) * 1000, 2)
    rows = {}
    for key in CASES:
        case = questions[key]
        scope = search.prepare_scope(case["question"], case["as_of"])
        dense, requested, tokens = dense_order(case, scope, cache / f"{key}.json", live=live)
        lexical = hybrid.bm25(case["question"], list(scope.chunks.values()), limit=len(scope.chunks))
        openings = {key for key, chunk in scope.chunks.items() if chunk["start"] == 0}
        rows[key] = evaluate(case["question"], dense, lexical, labels[key]["evidence"], scorer,
                             sources, openings)
        rows[key].update(as_of=scope.when, eligible=len(scope.chunks), embedding_requests=int(requested),
                         original_embedding_tokens=tokens)
    return {"wording": "paraphrases" if paraphrases else "original", "load_ms": load_ms,
            "summary": {d: summarize(rows, d) for d in DEPTHS}, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", action="store_true", help="Up to 15 embeddings and read-only searches")
    parser.add_argument("--paraphrases", action="store_true", help="Use the separate wording validation set")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        print(json.dumps(compare(live=args.live, paraphrases=args.paraphrases), indent=2))
    except (ImportError, FileNotFoundError):
        raise SystemExit("Check the optional CPU packages, model files and local ranking cache.") from None
    except Exception as exc:
        raise SystemExit(f"Evaluation stopped ({type(exc).__name__}). Check files and usage before retrying.") from None
