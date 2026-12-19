"""Evaluate frozen financial questions. Offline by default, no answer generation."""

import argparse
import json
import logging
from collections import Counter

from evaluation.financial_cases import CASES
from src.rag.financial_guards import guard
from src.rag.financial_evidence import VERSION, classify
from evaluation.financial_siblings import review
from src.core.prompt_loader import load_financial_check
from src.rag import chat, financial_search
from src.rag.financial_index import search_snapshot
from src.rag.financial import HOME
from src.rag.chunking import ChunkingError
from src.rag.ingestion import IngestionError
from src.rag.mistral_embeddings import EmbeddingError
from src.rag.vector_store import VectorStoreError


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
