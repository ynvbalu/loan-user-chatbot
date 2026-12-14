"""Preview one saved W2.7.3 case, or use --live for at most one chat request."""

import argparse
import json
import logging
from pathlib import Path

from evaluation.compare_hybrid import CASES, ROOT
from src.core.prompt_loader import PromptConfigError, load_rag_prompt
from src.rag import chat, retriever, search
from src.rag.chunking import ChunkingError
from src.rag.ingestion import IngestionError
from src.rag.mistral_embeddings import EmbeddingError
from src.rag.vector_store import VectorStoreError


def evaluate(report: dict, case_id: str, version: str, *, live: bool = False) -> dict:
    """Rejoin IDs to verified, dated text. Never accept questions or passages from the report."""
    if case_id not in CASES or report["wording"] != "accuracy_validation":
        raise ValueError("Unexpected evaluation set")
    question = json.loads((ROOT / "accuracy_validation.json").read_bytes())[case_id]
    dates = {row["id"]: row["as_of"] for row in json.loads((ROOT / "questions.json").read_bytes())}
    case = report["cases"][case_id]
    ids = case["refined"]["chunk_ids"]
    if (case["as_of"] != dates[case_id] or not isinstance(ids, list)
            or len(ids) != search.TOP_K or len(set(ids)) != search.TOP_K):
        raise ValueError("Invalid ranking")
    load_rag_prompt(version)  # Validate previews as well as live requests.
    scope = search.prepare_scope(question, dates[case_id])
    passages = [search.passage(scope.chunks[key]) for key in ids]
    result = {
        "case": case_id, "as_of": scope.when, "prompt_version": version, "chunk_ids": ids,
        "status": "preview", "chat_requests": 0, "passages_sent": 0,
    }
    if live:
        model, budget = chat.client()
        result.update(retriever._answer_from_passages(question, scope.when, passages, version, model, budget))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("report", type=Path)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--prompt-version", choices=retriever.ANSWER_VERSIONS, required=True)
    parser.add_argument("--live", action="store_true", help="Send this synthetic case to the selected chat provider")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        result = evaluate(json.loads(args.report.read_bytes()), args.case, args.prompt_version, live=args.live)
    except chat.AnswerError:
        parser.error("Chat unavailable. Check provider usage before retrying.")
    except (KeyError, TypeError, ValueError, OSError, IngestionError, ChunkingError, EmbeddingError,
            VectorStoreError, PromptConfigError):
        parser.error("Check the saved ranking, prompt and local training corpus.")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
