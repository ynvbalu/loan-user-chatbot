"""Score a fixed 15-question sample. By default only local BM25 runs."""

import argparse
import json
import logging
from pathlib import Path
from statistics import mean

from evaluation.compare_filters import score
from src.rag import hybrid_search
from src.rag.chunking import ChunkingError
from src.rag.ingestion import IngestionError
from src.rag.mistral_embeddings import EmbeddingError
from src.rag.vector_store import VectorStoreError

ROOT = Path(__file__).parent
CASES = ("01", "02", "03", "04", "05", "08", "09", "10", "16", "17", "20", "23", "24", "25", "28")


def measure(case: dict, evidence: list[dict], *, live: bool) -> dict:
    report = hybrid_search.run(case["question"], as_of=case["as_of"], live=live, include_pool=True)
    row = {
        "as_of": report["as_of"], "eligible": report["eligible"],
        "candidates": report["candidate_counts"],
        "embedding_requests": report["embedding_requests"],
        "embedding_prompt_tokens": report["embedding_prompt_tokens"],
        "rankings": {},
    }
    for name, hits in report["results"].items():
        row["rankings"][name] = {
            **score(hits, evidence),
            "chunk_ids": [hit["chunk_id"] for hit in hits],
        }
    if live:
        row["found_in_pool"] = score(report["pool"], evidence)["found"]
    return row


def compare(*, live: bool = False) -> dict:
    questions = {row["id"]: row for row in json.loads((ROOT / "questions.json").read_bytes())}
    labels = json.loads((ROOT / "expected_evidence.json").read_bytes())
    if any(key not in questions or not labels[key]["evidence"] for key in CASES):
        raise ValueError("Expected an answerable case with evidence")
    rows = {}
    for key in CASES:
        rows[key] = measure(questions[key], labels[key]["evidence"], live=live)
    summary = {}
    for method in ("bm25", "dense", "rrf") if live else ("bm25",):
        scores = [row["rankings"][method] for row in rows.values()]
        summary[method] = {
            "mean_recall_at_5": mean(s["recall_at_5"] for s in scores),
            "found": sum(s["found"] for s in scores),
            "required": sum(s["required"] for s in scores),
        }
    return {"candidate_limit": hybrid_search.DEPTH, "summary": summary, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", action="store_true",
                        help="Use up to 15 Mistral query embeddings and 15 read-only Qdrant searches")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(compare(live=parser.parse_args().live), indent=2))
    except (ChunkingError, IngestionError, EmbeddingError, VectorStoreError) as exc:
        raise SystemExit(f"Comparison stopped. {exc}. Check usage before retrying.") from None
    except (OSError, ValueError, TypeError, KeyError):
        raise SystemExit("Check the local corpus and evaluation files before retrying.") from None
