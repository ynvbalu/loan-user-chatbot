"""Preview policy scope, or use --live for one read-only retrieval and a cited answer."""

import argparse
import json
import logging
import re
import sys
from datetime import date, timedelta

from langchain_core.messages import HumanMessage, SystemMessage

from src.core.prompt_loader import PromptConfigError, load_rag_prompt

from . import search
from .chunking import ChunkingError
from .citations import abstain, locate, resolve, routing_lookup
from .ingestion import IngestionError
from .mistral_embeddings import EmbeddingError
from .vector_store import VectorStoreError

PROMPT_VERSION = "v2"
# Provisional for the current Mistral corpus. Similarity alone cannot establish support.
MIN_SCORE = 0.70
_DOCUMENT = r"\b[A-Z]+(?:-[A-Z]+)*-\d{3}\b"
_REQUIRED = re.compile(
    rf"\b(?:must (?:satisfy|comply with|follow)|requires?|subject to|governed by)\s+({_DOCUMENT})",
    re.IGNORECASE,
)
_BEFORE_REVISION = re.compile(
    r"\s+the day before (?:the )?([a-z]+) (\d{1,2})(?:,? (\d{4}))? revision[?.]?$",
    re.IGNORECASE,
)


class AnswerError(Exception):
    """A safe diagnostic independent of provider exceptions and raw model replies."""


def _client():
    # The local preview and standalone search must work without chat credentials.
    try:
        from src.config import settings
        from src.core.context import budget
        from src.core.llm_factory import create_llm

        model = create_llm(settings.LLM_PROVIDER, settings.LLM_MODEL, settings.LLM_API_KEY,
                           settings.OUTPUT_TOKEN_RESERVE, timeout=settings.MODEL_TIMEOUT_SECONDS)
        return model, budget
    except (ValueError, RuntimeError, OSError):
        raise AnswerError("Check the selected chat provider, credentials and token budget") from None


def _generate(question: str, report: dict, system: str, model, budget) -> dict:
    from src.core.context import ContextLimitExceeded, serialize

    candidates = [hit for hit in report["results"] if hit["score"] >= MIN_SCORE]
    if not candidates:
        return abstain("weak_or_missing_evidence")
    # Resolve a relative date only inside the already authorized search scope.
    revision = _BEFORE_REVISION.search(question)
    if revision:
        boundary = date.fromisoformat(report["as_of"]) + timedelta(days=1)
        month, day, year = revision.groups()
        if (boundary.strftime("%B").lower() != month.lower() or boundary.day != int(day)
                or (year and boundary.year != int(year))):
            return abstain("date_mismatch")
        candidates = [hit for hit in candidates if hit["effective_until"] == boundary.isoformat()]
        if not candidates:
            return abstain("date_mismatch")
        question = question[:revision.start()].rstrip() + "?"
    available = {f"E{i}": hit for i, hit in enumerate(candidates, 1)}
    location = locate(question, available)
    if location:
        return location
    clarified, direct_quote = routing_lookup(question, available)
    # The trusted policy date is already in the system message. Ask the direct
    # question in the same tense as the selected edition, without changing retrieval.
    generation_question = clarified if revision else question
    evidence = {}
    messages = []
    rows = []
    instructions = SystemMessage(content=system.format(as_of=report["as_of"]))
    for label, hit in available.items():
        row = {"source": label, **{key: hit[key] for key in (
            "document_id", "title", "version", "effective_from", "effective_until",
            "section", "heading", "text",
        )}}
        data = serialize({"question": generation_question, "evidence": [*rows, row]})
        candidate = [instructions, HumanMessage(content=data)]
        try:
            budget.remaining_tokens(candidate)
        except ContextLimitExceeded:
            # Preserve whole passages and never accept citations to omitted text.
            break
        messages = candidate
        evidence[label] = hit
        rows.append(row)

    if not evidence:
        return abstain("context_limit")

    # An explicit dependency can veto an answer, never widen the search or trigger a tool.
    required = set(re.findall(_DOCUMENT, question.upper()))
    for hit in evidence.values():
        required.update(doc.upper() for doc in _REQUIRED.findall(hit["text"]))
    if not required.issubset({hit["document_id"] for hit in evidence.values()}):
        return abstain("missing_policy")

    try:
        reply = model.invoke(messages, response_format={"type": "json_object"})
    except Exception:
        raise AnswerError("Chat request failed. Check provider usage before retrying") from None

    if (reply.tool_calls or reply.invalid_tool_calls or reply.additional_kwargs.get("refusal")
            or reply.response_metadata.get("finish_reason") not in (None, "stop")):
        result = abstain("invalid_response")
    else:
        result = resolve(reply.content, evidence)
        if direct_quote and result.get("reason") == "missing_support" and len(evidence) == len(available):
            result = direct_quote
        cited = {citation["document_id"] for citation in result["citations"]}
        if result["status"] == "answered" and not required.issubset(cited):
            result = abstain("missing_support")
    return {
        **result, "passages_sent": len(evidence), "chat_requests": 1,
        "chat_tokens": (reply.usage_metadata or {}).get("total_tokens"),
    }


def run(question: str, *, as_of: str | None = None, live: bool = False) -> dict:
    """Keep previews offline and use at most one chat call after verified retrieval."""
    system = load_rag_prompt(PROMPT_VERSION)
    if live:
        model, budget = _client()
    retrieved = search.run(question, as_of=as_of, live=live)
    # Keep the question, raw completions and full search payload out of the report.
    report = {
        "status": "preview", "as_of": retrieved["as_of"], "eligible": retrieved["eligible"],
        "prompt_version": PROMPT_VERSION, "embedding_model": retrieved["model"],
        "embedding_prompt_tokens": retrieved["prompt_tokens"],
        "embedding_requests": retrieved["requests_to_mistral"],
        "chat_requests": 0, "chat_tokens": None, "passages_sent": 0,
    }
    if live:
        report.update(_generate(question.strip(), retrieved, system, model, budget))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("question", help="Use only synthetic policy questions")
    parser.add_argument("--as-of", help="Policy date YYYY-MM-DD, defaults to the library reference date")
    parser.add_argument("--live", action="store_true", help="Use embedding and chat credits for one question")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(args.question, as_of=args.as_of, live=args.live), indent=2))
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError, PromptConfigError, AnswerError) as exc:
        print(f"Policy answer unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Cannot read the local policy files.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
