"""Compare top-five retrieval scopes on three synthetic cases. Preview is offline."""

import argparse
import json
import logging
from pathlib import Path

from evaluation.compare_chunks import location
from src.rag import search
from src.rag.chunking import ChunkingError
from src.rag.ingestion import IngestionError
from src.rag.metadata_filters import Filters
from src.rag.mistral_embeddings import EmbeddingError
from src.rag.vector_store import VectorStoreError

ROOT = Path(__file__).parent
# Case 08's explicit operator knows the reassignment context. The model sees only the question.
EXPLICIT = {"05": "LOAN-POL-001", "08": "LOAN-POL-001", "25": "LOAD-010"}


def score(hits: list[dict], references: list[dict]) -> dict:
    """Count each labeled anchor once, including when two overlapping chunks match."""
    ranks = [
        next((hit["rank"] for hit in hits if location(hit) == location(ref)
              and " ".join(ref["anchor"].split()) in " ".join(hit["text"].split())), None)
        for ref in references
    ]
    found = sum(rank is not None for rank in ranks)
    return {"ranks": ranks, "found": found, "required": len(ranks),
            "recall_at_5": found / len(ranks) if ranks else None}


def compare(*, live: bool = False) -> dict:
    questions = {row["id"]: row for row in json.loads((ROOT / "questions.json").read_bytes())}
    labels = json.loads((ROOT / "expected_evidence.json").read_bytes())
    cases = {}
    for key, document in EXPLICIT.items():
        case = questions[key]
        result = search.run_variants(case["question"], {
            "baseline": Filters(),
            "explicit": Filters(document_id=document),
            "inferred": Filters(infer=True),
        }, as_of=case["as_of"], live=live)
        for variant in result["variants"].values():
            hits = variant.pop("results")
            if live:
                variant.update(score(hits, labels[key]["evidence"]))
        cases[key] = result
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", action="store_true",
                        help="Up to three chat extractions, three embeddings and nine read-only searches")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(compare(live=parser.parse_args().live), indent=2))
    except (ChunkingError, IngestionError, EmbeddingError, VectorStoreError) as exc:
        raise SystemExit(f"Comparison stopped. {exc}. Check usage before retrying.") from None
    except (OSError, ValueError, TypeError, KeyError):
        raise SystemExit("Check the local evaluation files before retrying.") from None
