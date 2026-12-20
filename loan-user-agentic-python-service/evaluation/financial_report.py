"""Verify a completed financial comparison offline. Export shareable scores without raw replies."""
import argparse
import csv
import json
from math import ceil
from statistics import mean, median

from evaluation.compare_financial import EMBEDDING_RATE
from evaluation.financial_experiment import (HOLDOUT, MODES, PROTOCOL_VERSION, RUN, prepare, protocol_settings,
                                             rank, restore, scope, short)
from evaluation.financial_windows import coverage, passages, targets
from src.core.financial_chat import format_selection
from src.rag.chunking import offline_encoder
from src.rag.financial import HOME
from src.rag.financial_index import reviewed_chunks
from src.rag.financial_clauses import assignment_event, procedure_pair, select
from src.rag.financial_evidence import PROCEDURE_VERSION, VERSION, eligible_labels
from src.rag.financial_search import SOURCES, _passage
from src.rag.ingestion import publish_snapshot


def verify_row(case, mode, row, chunks, labels, initial):
    """Recheck the ranked scope, exact quote provenance and source spans independently."""
    sent, selected = row["sent"], row["selected"]
    if (row["case"] != case.id or row["mode"] != mode or row["scope"] != scope(case)
            or row["required"] != list(case.required) or row["model_calls"] != 1
            or initial != row["dense"] or sorted(row["ranked"]) != sorted(initial)
            or (not MODES[mode][1] and row["ranked"] != initial)
            or len(set(sent)) != len(sent) or len(sent) != min(5, len(initial))
            or not set(selected) <= set(sent) <= set(initial) or len(set(selected)) != len(selected)
            or bool(selected) != (row["decision"] == "supported")):
        raise ValueError("Unexpected experiment result")
    refs = [chunks[key] for key in selected]
    direct = 0
    for c in refs:
        doc = SOURCES[c["source_id"]]
        url = (f'{doc.edition_url}#page={c["page"]}' if doc.historical
               else f'{doc.url}#{c["anchor"]}')
        if (doc.edition not in row["answer"] or c["text"] + "\n" + url not in row["answer"]
                or c["authority"] != scope(case)):
            raise ValueError("Citation or extract mismatch")
        direct += bool(coverage(case.required, labels, [c])[0])
    # Replay context recovery from the recorded ranking, including the original
    # label order. Membership in the candidate pool alone is insufficient.
    ranked = [dict(_passage(chunks[s]), rank=i) for i, s in enumerate(row["ranked"], 1)]
    hits = select(case.question, ranked)
    if [h["citation"]["chunk_id"] for h in hits] != [chunks[s]["chunk_id"] for s in sent]:
        raise ValueError("Unexpected ordered shortlist")
    steps = procedure_pair(case.question, hits)
    choices = eligible_labels(hits, assignment_event(case.question, hits), steps)
    positions = [sent.index(s) for s in selected]
    if row["prompt"] != (PROCEDURE_VERSION if len(steps) == 2 else VERSION):
        raise ValueError("Unexpected evidence prompt")
    if row["eligible"] != choices or any(f"E{i + 1}" not in choices for i in positions):
        raise ValueError("Unexpected evidence eligibility")
    expected = ""
    if row["decision"] in ("supported", "abstain"):
        expected = format_selection(scope(case), hits, row["decision"], positions, row["query_tokens"]).message
    if row["answer"] != expected:
        raise ValueError("Formatted answer mismatch")
    retrieved, _ = coverage(case.required, labels, [chunks[key] for key in sent])
    cited, extra = coverage(case.required, labels, refs)
    passed = (cited == list(case.required) and not extra if case.required
              else row["decision"] == "abstain")
    if (retrieved, cited, extra, passed) != (row["retrieved"], row["cited"], row["extra"], row["passed"]):
        raise ValueError("Evidence scores changed")
    return direct


def verified_rows(state, indexes, labels):
    records = state["rows"]
    if (set(records) != {case.id + mode for case in HOLDOUT for mode in MODES}
            or set(state["queries"]) != {case.id for case in HOLDOUT}):
        raise ValueError("Missing or duplicate combinations")
    for case in HOLDOUT:
        query = state["queries"][case.id]
        for mode, (name, rerank) in MODES.items():
            row = records[case.id + mode]
            chunks = {short(c): c for c in indexes[name][0]}
            initial = [short_from_hit(h, indexes[name][0]) for h in rank(case, indexes[name], query["vector"])]
            direct = verify_row(case, mode, row, chunks, labels, initial)
            if row["query_tokens"] != query["tokens"] or row["query_ms"] != query["ms"]:
                raise ValueError("Mismatched query")
            yield dict(row, splitter=name, rerank=rerank, direct=direct)


def short_from_hit(hit, chunks):
    return short(next(c for c in chunks if c["chunk_id"] == hit["citation"]["chunk_id"]))


def export_row(row):
    """List the sent locations in final order, with matching original and reranked positions."""
    result = {k: row[k] for k in ("case", "mode", "splitter", "rerank", "scope", "prompt", "decision", "passed")}
    result.update(required=len(row["required"]), retrieved=len(row["retrieved"]), cited=len(row["cited"]),
                  direct_citations=row["direct"], citations=len(row["selected"]), pool=len(row["dense"]))
    for key in ("dense", "ranked"):
        result[key + "_positions"] = " | ".join(str(row[key].index(s) + 1) for s in row["sent"])
    for key in ("sent", "selected"):
        result[key] = " | ".join(row[key])
    result["eligible_labels"] = " | ".join(row["eligible"])
    result["missing_from_answer"] = " | ".join(k for k in row["required"] if k not in row["cited"])
    for key in ("query_ms", "rank_ms", "rerank_ms", "selection_ms", "answer_ms", "total_ms",
                "query_tokens", "input_tokens", "output_tokens", "chat_usd"):
        result[key] = row[key]
    return result


def summarize(rows):
    positives = [r for r in rows if r["required"]]
    negatives = [r for r in rows if not r["required"]]
    times = sorted(r["total_ms"] for r in rows)
    result = dict(passed=sum(r["passed"] for r in rows), positives=sum(r["passed"] for r in positives),
                  abstained=sum(r["decision"] == "abstain" for r in negatives),
                  false_abstentions=sum(r["decision"] == "abstain" for r in positives),
                  citations=sum(len(r["selected"]) for r in rows), direct=sum(r["direct"] for r in rows),
                  median_ms=median(times), p95_ms=times[ceil(.95 * len(times)) - 1],
                  mean_rerank_ms=round(mean(r["rerank_ms"] for r in rows), 3))
    for measure in ("retrieved", "cited"):
        result[measure] = sum(len(r[measure]) for r in positives)
        result[measure + "_mean"] = mean(len(r[measure]) / len(r["required"]) for r in positives)
        result[measure + "_complete"] = sum(r[measure] == r["required"] for r in positives)
    for key in ("input_tokens", "output_tokens", "chat_usd"):
        values = [r[key] for r in rows]
        result[key] = None if None in values else round(sum(values), 9)
    return result


def report(version=PROTOCOL_VERSION):
    if version not in (8, PROTOCOL_VERSION):
        raise ValueError("Unsupported comparison version")
    folder = RUN / f"run-v{version}"
    chunks = reviewed_chunks(HOME)
    indexes, setup = prepare(list(passages(chunks)), offline_encoder(), RUN, cached_only=True)
    path = folder / "results.json"
    model = json.loads(path.read_bytes())["data"]["protocol"]["model"]
    state = restore(path, dict(protocol_settings(), protocol_version=version, model=model, setup=setup))
    rows = list(verified_rows(state, indexes, targets(chunks)))
    modes = {mode: summarize([r for r in rows if r["mode"] == mode]) for mode in MODES}
    queries = [q["tokens"] for q in state["queries"].values()]
    usage = [setup["sentence_tokens"], setup["index_tokens"], *queries]
    costs = [m["chat_usd"] for m in modes.values()]
    cost = None if None in usage + costs else round(sum(costs) + sum(usage) * EMBEDDING_RATE / 1e6, 9)
    query_cost = None if None in queries + costs else round(sum(costs) + sum(queries) * EMBEDDING_RATE / 1e6, 9)
    summary = dict(model=model, started=state["started"], finished=state["updated"], modes=modes,
                   setup=setup, embedding_tokens_with_setup=None if None in usage else sum(usage),
                   query_tokens=None if None in queries else sum(queries), evaluation_usd=query_cost,
                   estimated_usd_with_setup=cost)
    with (folder / "scores.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(export_row(rows[0])), lineterminator="\n")
        writer.writeheader()
        writer.writerows(map(export_row, rows))
    publish_snapshot(folder / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=int, choices=(8, PROTOCOL_VERSION), default=PROTOCOL_VERSION,
                        help="Recheck the completed pre-review run (8) or the current protocol")
    print(json.dumps(report(parser.parse_args().run), indent=2))
