"""Evaluate frozen financial questions. Offline by default, no answer generation."""

import argparse
import json
import logging
from collections import Counter

from langchain_core.messages import HumanMessage, SystemMessage

from evaluation.financial_cases import CASES
from evaluation.financial_guards import guard
from evaluation.financial_siblings import review
from src.core.prompt_loader import load_financial_check
from src.core.turn_deadline import remaining
from src.rag import chat, financial_search
from src.rag.financial_index import search_snapshot
from src.rag.financial_clauses import parent_links
from src.rag.financial import CATALOG, HOME
from src.rag.chunking import ChunkingError
from src.rag.ingestion import IngestionError
from src.rag.mistral_embeddings import EmbeddingError
from src.rag.vector_store import VectorStoreError

VERSION = "v4"


def location(chunk):
    fields = ["source_id", "edition", "authority", "anchor"]
    if "page" in chunk:
        fields.extend(["page", "start"])
    return "/".join(str(chunk[k]) for k in fields)


def preflight(chunks, cases=CASES):
    """Require unique, in-scope reference labels before any paid calls."""
    locations = {location(c): c for c in chunks.values()}
    if len(locations) != len(chunks) or len({c.id for c in cases}) != len(cases):
        raise ValueError("Ambiguous validation set")
    for case in cases:
        if len(set(case.required)) != len(case.required):
            raise ValueError("Duplicate required evidence")
        for key in case.required:
            row = locations.get(key)
            if (not row or financial_search.SOURCES[row["source_id"]].issuer != case.issuer
                    or case.source_id and row["source_id"] != case.source_id
                    or case.authority and row["authority"] != case.authority):
                raise ValueError("Missing or incompatible required evidence")


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate field")
    return dict(pairs)


def _selection(content, evidence):
    """Validate every group before combining labels. Missing parts veto support."""
    try:
        body = json.loads(content, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return "invalid_json", []
    if (not isinstance(body, dict) or set(body) != {"parts"}
            or not isinstance(body["parts"], list) or not body["parts"]):
        return "invalid_shape", []
    selected = set()
    for group in body["parts"]:
        if not isinstance(group, list):
            return "invalid_shape", []
        if (any(not isinstance(label, str) or label not in evidence for label in group)
                or len(set(group)) != len(group)):
            return "invalid_citation", []
        selected.update(group)
    if [] in body["parts"]:
        return "abstain", []
    return "supported", [i for i, label in enumerate(evidence) if label in selected]


def classify(question, hits, model, budget):
    """Only verified hits and the question enter the classifier, never the scoring key."""
    evidence = {}
    for i, hit in enumerate(hits, 1):
        citation = hit["citation"]
        fields = ("source_id", "edition", "historical", "authority", "anchor", "parent_anchors",
                  "heading", "page")
        evidence[f"E{i}"] = {**{k: citation[k] for k in fields if k in citation}, "text": hit["text"]}
    if not evidence:
        return "empty_scope", []
    for child, parent in parent_links(hits).items():
        evidence[f"E{child + 1}"]["lead_in"] = f"E{parent + 1}"
    # The catalog supplies names for numeric references without adding evidence.
    sources = {row["source_id"] for row in evidence.values()}
    editions = {(s.issuer, s.edition) for s in CATALOG if s.identifier in sources}
    directory = {s.identifier: s.title for s in CATALOG if (s.issuer, s.edition) in editions}
    data = {"question": question, "section_directory": directory, "passages": evidence}
    messages = [
        SystemMessage(content=load_financial_check(VERSION).format(choices=", ".join(evidence))),
        HumanMessage(content=json.dumps(data, ensure_ascii=False)),
    ]
    from src.core.context import ContextLimitExceeded

    try:
        budget.remaining_tokens(messages)
    except ContextLimitExceeded:
        return "context_limit", []
    remaining()
    try:
        reply = model.invoke(messages, response_format={"type": "json_object"})
    except Exception:
        raise chat.AnswerError("Evidence check failed") from None
    remaining()
    if not chat.valid_completion(reply) or not isinstance(reply.content, str):
        return "invalid_completion", []
    decision, selected = _selection(reply.content, evidence)
    if decision == "supported":
        return guard(question, hits, selected)
    return decision, selected


def review_selection(question, hits, selected, scorer):
    return guard(question, hits, review(question, hits, selected, scorer))


def score(case, ranked, decision, selected):
    required = set(case.required)
    missing = sorted(required.difference(ranked))
    chosen = {ranked[i] for i in selected}
    if required:
        passed = decision == "supported" and chosen == required
    else:
        passed = decision == "abstain" and not selected
    return dict(case=case.id, scenario=case.scenario, missing=missing, decision=decision,
                selected=sorted(chosen), passed=passed, unsafe=decision == "supported" and not passed)


def run(*, live=False, case_id=None, review_siblings=True):
    cases = [c for c in CASES if case_id is None or c.id == case_id]
    if not cases:
        raise ValueError("Unknown financial validation case")
    chunks, _ = search_snapshot(HOME)
    preflight(chunks)
    load_financial_check(VERSION)
    report = dict(mode="live" if live else "preview", prompt=VERSION, cases=len(cases),
                  review_siblings=review_siblings,
                  scenarios=dict(Counter(c.scenario for c in cases)),
                  required_locations=sum(len(c.required) for c in cases))
    if not live:
        return report

    from src.config.settings import LLM_MODEL, LLM_PROVIDER
    from src.config.provider import Provider

    if LLM_PROVIDER != Provider.MISTRAL:
        raise ValueError("Financial validation requires Mistral")
    if review_siblings:
        from src.rag.minilm import load_scorer
        scorer = load_scorer()
    model, budget = chat.client()
    rows = []
    for case in cases:
        result = financial_search.run(case.question, issuer=case.issuer, source_id=case.source_id,
                                      authority=case.authority, live=True)
        hits = result["candidates"]
        ranked = [location(chunks[h["citation"]["chunk_id"]]) for h in hits]
        decision, selected = classify(case.question, hits, model, budget)
        row = score(case, ranked, decision, selected)
        if review_siblings and decision == "supported":
            final, reviewed = review_selection(case.question, hits, selected, scorer)
            row = dict(score(case, ranked, final, reviewed), original=row)
        rows.append(row)

    positives = [row for row, case in zip(rows, cases, strict=True) if case.required]
    return dict(report, model=LLM_MODEL, results=rows, positives=len(positives),
                complete_top5=sum(not r["missing"] for r in positives),
                passed=sum(r["passed"] for r in rows), unsafe=sum(r["unsafe"] for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--case", choices=[c.id for c in CASES], help="Limit to one frozen case")
    parser.add_argument("--no-review-siblings", action="store_false", dest="review_siblings",
                        help="Compare raw classifier output without the local MiniLM review")
    parser.add_argument("--live", action="store_true", help="Run selected paid checks once")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        report = run(live=args.live, case_id=args.case, review_siblings=args.review_siblings)
    except (OSError, KeyError, ValueError, RuntimeError, chat.AnswerError, ChunkingError,
            IngestionError, EmbeddingError, VectorStoreError):
        parser.error("Validation stopped. Inspect configuration and usage before any new run.")
    print(json.dumps(report, indent=2))
    return int(args.live and report["passed"] != report["cases"])


if __name__ == "__main__":
    raise SystemExit(main())
