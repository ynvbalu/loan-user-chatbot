"""Offline preview by default. --prepare embeds the corpus, --live also scores 60 answers."""
import argparse
import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone
from time import perf_counter

import httpx

from evaluation.compare_financial import elapsed
from evaluation.financial_holdout import HOLDOUT
from evaluation.financial_validation import preflight
from evaluation.financial_windows import (BUDGET, VA_END, coverage, normalize, origin, passages,
                                          targets, unit_inputs, windows)
from src.config.pricing import RATES
from src.config.provider import Provider
from src.core.prompt_loader import load_financial_check
from src.rag import chat, financial_clauses, financial_evidence, financial_search, minilm, refresh
from src.rag.chunking import offline_encoder
from src.rag.embeddings import embedding_key
from src.rag.financial import HOME
from src.rag.financial_index import REVIEWED, reviewed_chunks
from src.rag.ingestion import publish_snapshot
from src.rag.mistral_embeddings import PINNED_MODEL, embed_batch, validate_vector
from src.rag.revisions import digest

RUN = HOME.parent / "financial-comparison"
PROTOCOL_VERSION = 9
RESULTS = RUN / f"run-v{PROTOCOL_VERSION}"
MODES = {"A": ("fixed", False), "B": ("fixed", True),
         "C": ("semantic", False), "D": ("semantic", True)}


def embed_texts(path, texts, *, cached_only=False):
    """Deduplicate identical inputs across arms. Resume only matching, verified batches."""
    pending = [{"prefix": "", "text": text} for text in dict.fromkeys(texts)]
    keys = [refresh._input(c) for c in pending]
    identity = digest([REVIEWED, keys, PINNED_MODEL])
    vectors, model, tokens = refresh._checkpoint(path, identity, keys, PINNED_MODEL)
    if cached_only:
        if len(vectors) != len(keys):
            raise ValueError("Missing local experiment vectors")
    else:
        _, tokens = refresh._generate(path, identity, pending, vectors, model, tokens, None)
    return {c["text"]: vectors[k] for c, k in zip(pending, keys, strict=True)}, tokens


def prepare(rows, encoder, folder, *, cached_only=False):
    sentences, sentence_tokens = embed_texts(folder / "sentences.json", unit_inputs(rows, encoder),
                                            cached_only=cached_only)
    indexes = {name: [c for row in rows for c in windows(row, encoder, vectors)]
               for name, vectors in (("fixed", None), ("semantic", sentences))}
    inputs = [c["prefix"] + c["text"] for chunks in indexes.values() for c in chunks]
    vectors, index_tokens = embed_texts(folder / "indexes.json", inputs, cached_only=cached_only)
    index = {}
    for name, chunks in indexes.items():
        matrix = normalize([vectors[c["prefix"] + c["text"]] for c in chunks])
        index[name] = (chunks, matrix)
    changed = {origin(c) for c in indexes["semantic"] if c["boundary"] == "semantic"}
    info = dict(sentence_inputs=len(sentences), sentence_tokens=sentence_tokens,
                index_inputs=len(vectors), index_tokens=index_tokens,
                chunks={k: len(v) for k, v in indexes.items()}, semantic_sources=len(changed),
                index_sha256=digest(indexes))
    return index, info


def scope(case):
    return case.authority or ("historical_manual" if case.issuer == "VA" else "regulation")


def rank(case, index, query):
    chunks, matrix = index
    allowed = [i for i, c in enumerate(chunks)
               if c["authority"] == scope(case)
               and financial_search.SOURCES[c["source_id"]].issuer == case.issuer
               and (not case.source_id or c["source_id"] == case.source_id)]
    if not allowed:
        raise ValueError("No eligible passages")
    scores = matrix[allowed] @ normalize([query])[0]
    order = sorted(range(len(allowed)), key=scores.__getitem__, reverse=True)
    pool = []
    for i in order[:financial_clauses.DEPTH]:
        c = chunks[allowed[i]]
        hit = financial_search._passage(c)
        pool.append(dict(hit, rank=len(pool) + 1, document_id=c["source_id"],
                         title=hit["citation"]["title"], heading=c["heading"]))
    return pool


def short(chunk):
    page = f'/p{chunk["page"]}' if "page" in chunk else ""
    return f'{chunk["source_id"]}/{chunk["anchor"]}{page}@{chunk["start"]}-{chunk["end"]}'


def evaluate(case, mode, pool, chunks, labels, scorer, client, query):
    from src.core.financial_chat import format_selection
    from src.core.token_usage import track_usage

    model, budget, rates = client
    start = perf_counter()
    ranked = minilm.rerank(case.question, pool, scorer) if MODES[mode][1] else pool
    rerank_ms = elapsed(start) if MODES[mode][1] else 0
    hits = financial_clauses.select(case.question, ranked)
    financial_clauses.mark_dependencies(hits, chunks.values())
    selection_ms = elapsed(start) - rerank_ms
    start = perf_counter()
    with track_usage(rates) as tracker:
        decision, indices = financial_evidence.classify(case.question, hits, model, budget)
    metrics = tracker.snapshot()
    if decision in ("supported", "abstain"):
        response = format_selection(scope(case), hits, decision, indices, query["tokens"])
        answer = response.message
    else:
        answer = ""
    answer_ms = elapsed(start)

    def sources(items):
        return [chunks[h["citation"]["chunk_id"]] for h in items]

    sent = sources(hits)
    selected = [sent[i] for i in indices]
    retrieved, _ = coverage(case.required, labels, sent)
    cited, extra = coverage(case.required, labels, selected)
    if case.required:
        passed = decision == "supported" and len(cited) == len(case.required) and extra == 0
    else:
        passed = decision == "abstain" and not selected
    total = query["ms"] + query["rank_ms"] + selection_ms + rerank_ms + answer_ms
    steps = financial_clauses.procedure_pair(case.question, hits)
    direct = financial_clauses.assignment_event(case.question, hits)
    return dict(case=case.id, mode=mode, scope=scope(case), decision=decision, passed=passed,
                prompt=financial_evidence.PROCEDURE_VERSION if len(steps) == 2 else financial_evidence.VERSION,
                eligible=financial_evidence.eligible_labels(hits, direct, steps),
                required=list(case.required), retrieved=retrieved, cited=cited, extra=extra,
                dense=list(map(short, sources(pool))), ranked=list(map(short, sources(ranked))),
                sent=list(map(short, sent)), selected=list(map(short, selected)), answer=answer,
                query_ms=query["ms"], rank_ms=query["rank_ms"], rerank_ms=round(rerank_ms, 3),
                selection_ms=round(selection_ms, 3), answer_ms=round(answer_ms, 3),
                total_ms=round(total, 3), model_calls=metrics.model_calls,
                input_tokens=metrics.input_tokens, output_tokens=metrics.output_tokens,
                chat_usd=metrics.estimated_cost_usd, query_tokens=query["tokens"])


def save(path, state):
    publish_snapshot(path, {"data": state, "sha256": digest(state)})


def restore(path, protocol):
    if not path.exists():
        return dict(protocol=protocol, started=datetime.now(timezone.utc).isoformat(), queries={}, rows={})
    saved = json.loads(path.read_bytes())
    state = saved["data"]
    if saved["sha256"] != digest(state) or state["protocol"] != protocol:
        raise ValueError("Incompatible experiment checkpoint")
    return state


def execute(indexes, labels, scorer, client, path, protocol):
    state = restore(path, protocol)
    rows = state["rows"]
    with httpx.Client(trust_env=False) as http:
        for n, case in enumerate(HOLDOUT):
            if case.id not in state["queries"]:
                key = embedding_key()
                start = perf_counter()
                batch = embed_batch(http, key, [case.question])
                state["queries"][case.id] = dict(vector=batch.vectors[0], tokens=batch.prompt_tokens,
                                                  ms=round(elapsed(start), 3))
                save(path, state)
            query = state["queries"][case.id]
            validate_vector(query["vector"])
            # Rotate the starting arm to distribute warm-up and time drift.
            modes = list(MODES)
            pools = {}
            for mode in modes[n % 4:] + modes[:n % 4]:
                key = case.id + mode
                if key in rows:
                    continue
                name = MODES[mode][0]
                if name not in pools:
                    start = perf_counter()
                    pool = rank(case, indexes[name], query["vector"])
                    pools[name] = (pool, round(elapsed(start), 3))
                pool, rank_ms = pools[name]
                chunks = {c["chunk_id"]: c for c in indexes[name][0]}
                print(f"Starting {key}", flush=True)
                row = evaluate(case, mode, pool, chunks, labels, scorer, client, dict(query, rank_ms=rank_ms))
                rows[key] = row
                state["updated"] = datetime.now(timezone.utc).isoformat()
                save(path, state)
                print(f'{len(rows)}/60 {key} {row["decision"]} {row["total_ms"]} ms', flush=True)
    return len(rows)


def protocol_settings():
    return dict(source_sha256=REVIEWED, questions_sha256=digest([asdict(c) for c in HOLDOUT]),
                focus_sha256=digest(financial_evidence.FOCUS_NOTE),
                schema_sha256=digest(financial_evidence.selection_format(
                    [f"E{i + 1}" for i in range(financial_clauses.TOP_K)])),
                prompt_sha256=digest(load_financial_check(financial_evidence.VERSION)),
                procedure_sha256=digest(load_financial_check(financial_evidence.PROCEDURE_VERSION)),
                procedure_prompt=financial_evidence.PROCEDURE_VERSION,
                prompt=financial_evidence.VERSION, embedding=PINNED_MODEL, va_end=VA_END,
                budget=asdict(BUDGET), assets=minilm.ASSETS, protocol_version=PROTOCOL_VERSION)


def run(*, prepare_only=False, live=False):
    chunks = reviewed_chunks(HOME)
    preflight({c["chunk_id"]: c for c in chunks}, HOLDOUT)
    labels, rows, encoder = targets(chunks), list(passages(chunks)), offline_encoder()
    protocol = protocol_settings()
    info = dict(passages=len(rows), questions=len(HOLDOUT), rows=len(HOLDOUT) * len(MODES),
                facts=sum(len(c.required) for c in HOLDOUT),
                sentence_inputs=len(set(unit_inputs(rows, encoder))))
    if not (live or prepare_only):
        return dict(info, mode="preview")
    from src.config.settings import LLM_MODEL, LLM_PROVIDER
    if LLM_PROVIDER != Provider.MISTRAL:
        raise ValueError("Select Mistral for this experiment")
    scorer = minilm.load_scorer()
    RUN.mkdir(parents=True, exist_ok=True)
    with refresh._writer(RUN):
        indexes, setup = prepare(rows, encoder, RUN)
        protocol.update(setup=setup, model=LLM_MODEL)
        if prepare_only:
            return dict(info, mode="prepared", setup=setup)
        client = (*chat.client(), RATES.get((LLM_PROVIDER, LLM_MODEL)))
        count = execute(indexes, labels, scorer, client, RESULTS / "results.json", protocol)
        return dict(info, mode="live", completed=count, setup=setup)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--prepare", action="store_true", dest="prepare_only")
    options.add_argument("--live", action="store_true")
    logging.disable(logging.WARNING)
    try:
        print(json.dumps(run(**vars(parser.parse_args()))))
    except Exception as exc:
        parser.error(f"{type(exc).__name__}. Stopped. Check local checkpoints and usage before resuming.")
