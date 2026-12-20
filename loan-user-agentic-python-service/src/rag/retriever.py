"""Preview policy scope, or use --live for one read-only retrieval and a cited answer."""

import argparse
import json
import logging
import re
import sys
from datetime import date, timedelta

from langchain_core.messages import HumanMessage, SystemMessage

from src.core import retrieval_details
from src.core.prompt_loader import PromptConfigError, load_rag_prompt

from . import query_rewrite, search
from .chat import AnswerError, client as _client, valid_completion
from .chunking import ChunkingError
from .citations import abstain, locate, numbered_lines, resolve, routing_lookup
from .evidence import (RATE_REQUEST, asks_ceiling, choices, documented_rates, missing_condition,
                       prepare as prepare_evidence, roles, table_ranges,
                       workload_conditions, workload_rules)
from .ingestion import IngestionError
from .metadata_filters import Filters, add_arguments, from_args
from .mistral_embeddings import EmbeddingError
from .strategy import SearchStrategy
from .vector_store import VectorStoreError

PROMPT_VERSION = "v2"
ANSWER_VERSIONS = ("v2", "v3", "v4", "v5", "v6")
MIN_SCORE = search.MIN_SCORE
_DOCUMENT = r"\b[A-Z]+(?:-[A-Z]+)*-\d{3}\b"
_REQUIRED = re.compile(
    rf"\b(?:must (?:satisfy|comply with|follow)|requires?|subject to|governed by)\s+({_DOCUMENT})",
    re.IGNORECASE,
)
_BEFORE_REVISION = re.compile(
    r"\s+the day before (?:the )?([a-z]+) (\d{1,2})(?:,? (\d{4}))? revision[?.]?$",
    re.IGNORECASE,
)


def _generate(question: str, report: dict, version: str, model, budget) -> dict:
    candidates = report["results"]
    # Hybrid search filters its vector candidates before fusion. Lexical and
    # fused ranks have no cosine score and still require the same cited evidence.
    if report.get("strategy", SearchStrategy.SEMANTIC) == SearchStrategy.SEMANTIC:
        candidates = [hit for hit in candidates if hit["score"] >= MIN_SCORE]
    return _answer_from_passages(question, report["as_of"], candidates, version, model, budget)


def _answer_from_passages(question: str, as_of: str, candidates: list[dict], version: str, model, budget) -> dict:
    """Generate from already scoped and ranked passages. Evaluation can hold these fixed."""
    from src.core.context import ContextLimitExceeded, serialize

    if not candidates:
        return abstain("weak_or_missing_evidence")
    # Resolve a relative date only inside the already authorized search scope.
    revision = _BEFORE_REVISION.search(question)
    if revision:
        boundary = date.fromisoformat(as_of) + timedelta(days=1)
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
    rules = workload_rules(question, available)
    if len({(rule.value, rule.unit, rule.notes) for rule in rules}) > 1:
        return abstain("conflicting_evidence")
    if asks_ceiling(question) and len(roles(question)) == 1 and not rules:
        if any(roles(question) & roles(hit["text"]) and ("|" in hit["text"] or any(table_ranges(hit["text"])))
               for hit in available.values()):
            return abstain("missing_support", detail="incomplete_table")
        return abstain("missing_support", detail="missing_limit")
    conditions = workload_conditions(question, available, rules[0]) if rules else []
    if rules and missing_condition(question, conditions):
        return abstain("missing_support", detail="missing_condition")
    governing = {rules[0].source, *(key for key, _ in conditions)} if rules else set()
    rates = documented_rates(question, available) if RATE_REQUEST.search(question) else None
    if rates is not None and len(rates) != 1:
        return abstain("conflicting_evidence" if rates else "missing_rate")
    if rates and rules:
        # A workload-only rendering would silently omit the rate.
        return abstain("ambiguous_question")
    clarified, direct_quote = routing_lookup(question, available)
    # The trusted policy date is already in the system message. Ask the direct
    # question in the same tense as the selected edition, without changing retrieval.
    generation_question = clarified if revision else question
    evidence = {}
    messages = []
    rows = []
    use_lines = version in ("v4", "v5")
    contexts = {} if version == "v5" else None
    selections = {} if version == "v6" else None
    instructions = SystemMessage(content=load_rag_prompt(version).format(as_of=as_of))
    # After checking all candidates for conflicting limits, send only the
    # governing passages for this role. Keep their original rank labels.
    for label, hit in available.items():
        if governing and label not in governing:
            continue
        row = {"source": label, **{key: hit[key] for key in (
            "document_id", "title", "version", "effective_from", "effective_until",
            "section", "heading",
        )}}
        if selections is not None:
            row["blocks"], offered = choices(label, hit)
        elif contexts is not None:
            row["blocks"], context = prepare_evidence(hit)
        elif use_lines:
            row["lines"] = numbered_lines(hit["text"])
        else:
            row["text"] = hit["text"]
        if rules and rules[0].source == label and rules[0].table and version in ("v2", "v3", "v4"):
            # Keep the exact text or line numbers required by each citation format.
            row["table"] = rules[0].table
        data = serialize({"question": generation_question, "evidence": [*rows, row]})
        candidate = [instructions, HumanMessage(content=data)]
        try:
            budget.remaining_tokens(candidate)
        except ContextLimitExceeded:
            # A shorter subsequent passage can still fit without splitting one.
            if label in governing:
                return abstain("context_limit")
            continue
        messages = candidate
        evidence[label] = hit
        if selections is not None:
            selections.update(offered)
        if contexts is not None:
            contexts[label] = context
        rows.append(row)

    if not evidence:
        return abstain("context_limit")

    # An explicit dependency can veto an answer, never widen the search or trigger a tool.
    required = set(re.findall(_DOCUMENT, question.upper()))
    for hit in evidence.values():
        required.update(doc.upper() for doc in _REQUIRED.findall(hit["text"]))
    if not required.issubset({hit["document_id"] for hit in evidence.values()}):
        return abstain("missing_policy")

    # A timed-out HTTP turn may have left its retrieval worker running.
    from src.core.backend_client import remaining

    remaining()
    try:
        reply = model.invoke(messages, response_format={"type": "json_object"})
    except Exception:
        raise AnswerError("Chat request failed. Check provider usage before retrying") from None

    if (trace := retrieval_details.current.get()) and trace.ranking:
        trace.sent.update(hit["chunk_id"] for hit in evidence.values())
    if not valid_completion(reply):
        result = abstain("invalid_response")
    else:
        result = resolve(reply.content, evidence, use_lines=use_lines, contexts=contexts, selections=selections,
                         rule=rules[0] if rules else None, conditions=conditions,
                         rate=next(iter(rates.items())) if rates else None)
        # Only the legacy prompts use empty claims for the verified contact fallback.
        if direct_quote and result.get("failure_detail") == "empty_claims" and len(evidence) == len(available):
            result = direct_quote
        cited = {citation["document_id"] for citation in result["citations"]}
        if result["status"] == "answered" and not required.issubset(cited):
            result = abstain("missing_support", detail="required_document_uncited")
    return {
        **result, "passages_sent": len(evidence), "chat_requests": 1,
        "chat_tokens": (reply.usage_metadata or {}).get("total_tokens"),
    }


def run(question: str, *, as_of: str | None = None, live: bool = False, filters: Filters = Filters(),
        prompt_version: str | None = None, rewrite_query: bool = False,
        strategy: SearchStrategy = SearchStrategy.SEMANTIC) -> dict:
    """Keep previews offline. Optional filter extraction precedes answer generation."""
    version = PROMPT_VERSION if prompt_version is None else prompt_version
    load_rag_prompt(version)  # Validate and cache the template before any paid retrieval.
    model, budget = _client() if live else (None, None)
    options = {"rewriter": query_rewrite.bind(model, budget)} if rewrite_query else {}
    retrieved = search.run(question, as_of=as_of, live=live, filters=filters, strategy=strategy, **options)
    # Keep the question, raw completions and full search payload out of the report.
    report = {
        "status": "preview", "as_of": retrieved["as_of"], "eligible": retrieved["eligible"],
        "scope_size": retrieved["scope_size"], "filters": retrieved["filters"],
        "prompt_version": version, "embedding_model": retrieved["model"],
        "embedding_prompt_tokens": retrieved["prompt_tokens"],
        "embedding_requests": retrieved["requests_to_mistral"],
        "chat_requests": 0, "chat_tokens": None, "passages_sent": 0,
    }
    if "rewrite" in retrieved:
        report["rewrite"] = retrieved["rewrite"]
        if report["rewrite"]["status"] == "clarify":
            return {**report, **abstain("ambiguous_question")}
    if live:
        report.update(_generate(question.strip(), retrieved, version, model, budget))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("question", help="Use only synthetic policy questions")
    parser.add_argument("--as-of", help="Policy date YYYY-MM-DD, defaults to the library reference date")
    parser.add_argument("--prompt-version", choices=ANSWER_VERSIONS, default=PROMPT_VERSION,
                        help="Select the standalone answer prompt (default: %(default)s)")
    query_rewrite.add_argument(parser)
    add_arguments(parser)
    parser.add_argument("--live", action="store_true", help="Use embedding and chat credits for one question")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        report = run(args.question, as_of=args.as_of, live=args.live, filters=from_args(args),
                     prompt_version=args.prompt_version, rewrite_query=args.rewrite_query)
        print(json.dumps(report, indent=2))
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError, PromptConfigError, AnswerError) as exc:
        print(f"Policy answer unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Cannot read the local policy files.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
