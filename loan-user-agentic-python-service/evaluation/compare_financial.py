"""Paired Mistral vs Mistral plus local MiniLM evaluation on a separate question set."""

import argparse
import json
import logging
from statistics import mean, median
from time import perf_counter

from evaluation import financial_validation as validation
from evaluation.financial_holdout import HOLDOUT
from evaluation.financial_independent import INDEPENDENT
from src.config.pricing import RATES
from src.config.provider import Provider
from src.rag import chat, financial_search, minilm
from src.rag.financial import HOME
from src.rag.financial_index import search_snapshot
from src.rag.ingestion import IngestionError
from src.rag.chunking import ChunkingError
from src.rag.mistral_embeddings import EmbeddingError
from src.rag.vector_store import VectorStoreError

# USD per million tokens, https://docs.mistral.ai/models/model-cards/mistral-embed-23-12
EMBEDDING_RATE = 0.10


def elapsed(start):
    return (perf_counter() - start) * 1000


def compare(case, chunks, model, budget, scorer, rates):
    from src.core.token_usage import track_usage

    start = perf_counter()
    report = financial_search.run(case.question, issuer=case.issuer, authority=case.authority,
                                  source_id=case.source_id, live=True)
    hits = report["candidates"]
    with track_usage(rates) as tracker:
        decision, selected = validation.classify(case.question, hits, model, budget)
    baseline_ms = elapsed(start)
    calls = 0

    def counted(question, pool):
        nonlocal calls
        calls += 1
        return scorer(question, pool)

    start = perf_counter()
    final, reviewed = decision, selected
    if decision == "supported":
        final, reviewed = validation.review_selection(case.question, hits, selected, counted)
    review_ms = elapsed(start)
    usage = tracker.snapshot()
    ranked = [validation.location(chunks[h["citation"]["chunk_id"]]) for h in hits]
    raw = validation.score(case, ranked, decision, selected)
    checked = validation.score(case, ranked, final, reviewed)
    dropped = set(raw["selected"]) - set(checked["selected"])
    return dict(case=case.id, scenario=case.scenario, positive=bool(case.required),
                required=len(case.required), missing=raw["missing"], decision=decision, reviewed_decision=final,
                raw=raw["passed"], reviewed=checked["passed"], dropped=sorted(dropped),
                raw_selected=raw["selected"], reviewed_selected=checked["selected"],
                lost_required=sorted(dropped.intersection(case.required)), scorer_calls=calls,
                baseline_ms=round(baseline_ms, 3), review_ms=round(review_ms, 3),
                embedding_tokens=report.get("prompt_tokens"), input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens, chat_usd=usage.estimated_cost_usd)


def summarize(rows):
    def total(key):
        values = [r[key] for r in rows]
        return None if None in values else sum(values)

    positives = [r for r in rows if r["positive"]]
    negatives = [r for r in rows if not r["positive"]]
    tokens, chat_cost = total("embedding_tokens"), total("chat_usd")
    cost = None if None in (tokens, chat_cost) else chat_cost + tokens * EMBEDDING_RATE / 1_000_000
    result = dict(positives=len(positives), negatives=len(negatives),
                  complete_top5=sum(not r["missing"] for r in positives),
                  missing_locations=sum(len(r["missing"]) for r in positives),
                  abstained_negatives=sum(r["reviewed_decision"] == "abstain" for r in negatives),
                  false_support=sum(r["reviewed_decision"] == "supported" for r in negatives),
                  scorer_cases=sum(bool(r["scorer_calls"]) for r in rows),
                  changed=sum(bool(r["dropped"]) for r in rows),
                  improved=sum(r["reviewed"] and not r["raw"] for r in rows),
                  regressed=sum(r["raw"] and not r["reviewed"] for r in rows),
                  lost_required=sum(len(r["lost_required"]) for r in rows),
                  mean_review_ms=round(mean(r["review_ms"] for r in rows), 3),
                  embedding_tokens=tokens, input_tokens=total("input_tokens"),
                  output_tokens=total("output_tokens"),
                  shared_estimated_usd=None if cost is None else round(cost, 10))
    for mode in ("raw", "reviewed"):
        times = [r["baseline_ms"] + (r["review_ms"] if mode == "reviewed" else 0) for r in rows]
        result[mode] = dict(passed=total(mode), exact_positives=sum(r[mode] for r in positives),
                            mean_ms=round(mean(times), 3), median_ms=round(median(times), 3))
    return result


def run(*, live=False, emit=None, independent=False):
    cases = INDEPENDENT if independent else HOLDOUT
    chunks, _ = search_snapshot(HOME)
    validation.preflight(chunks, cases)
    validation.load_financial_check(validation.VERSION)
    report = dict(mode="live" if live else "preview", cases=len(cases), prompt=validation.VERSION,
                  dataset="independent" if independent else "holdout",
                  required_locations=sum(len(c.required) for c in cases))
    if not live:
        return report
    from src.config.settings import LLM_MODEL, LLM_PROVIDER

    if LLM_PROVIDER != Provider.MISTRAL:
        raise ValueError("Select Mistral for the comparison")
    start = perf_counter()
    scorer = minilm.load_scorer()
    startup = elapsed(start)
    model, budget = chat.client()
    rows = []
    for case in cases:
        row = compare(case, chunks, model, budget, scorer, RATES.get((LLM_PROVIDER, LLM_MODEL)))
        rows.append(row)
        if emit:
            emit(row)
    return dict(report, model=LLM_MODEL, load_ms=round(startup, 3), summary=summarize(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", action="store_true", help="Run 15 paid paired cases once")
    parser.add_argument("--independent", action="store_true", help="Use the post-PR #52 questions")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        args = parser.parse_args()
        report = run(live=args.live, independent=args.independent,
                     emit=lambda row: print(json.dumps(row), flush=True))
    except (OSError, KeyError, ValueError, RuntimeError, chat.AnswerError, ChunkingError,
            IngestionError, EmbeddingError, VectorStoreError):
        parser.error("Comparison stopped. Check usage and completed rows before another run.")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
