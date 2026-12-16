"""Validate the section-aware corpus and optionally embed it with Mistral."""

import argparse
import hashlib
import json
import logging
import os
import sys
from pathlib import Path

import httpx
import tiktoken
from dotenv import dotenv_values

from .chunking import OUTPUT as CHUNKS
from .chunking import REFERENCE_ENCODING, Budget, ChunkingError, build_chunks
from .ingestion import LIBRARY, SERVICE, IngestionError, ingest, publish_snapshot
from .mistral_embeddings import (
    DIMENSIONS,
    MAX_BATCH_BYTES,
    MAX_BATCH_SIZE,
    MODEL,
    MODEL_IDS,
    PINNED_MODEL,
    EmbeddingError,
    embed_batch,
    validate_text,
    validate_vector,
)

OUTPUT = CHUNKS.with_name("embeddings.json")
STRATEGY = "section_aware"
SCOPES = ("active", "archived")


def prepare(path: Path = CHUNKS, root: Path = LIBRARY) -> tuple[dict, list[dict]]:
    """Verify the saved file before any passage can leave the computer."""
    try:
        saved = json.loads(path.read_bytes())
    except (OSError, ValueError):
        raise EmbeddingError("Missing or unreadable chunks. Run src.rag.chunking") from None
    try:
        encoder = tiktoken.get_encoding(REFERENCE_ENCODING)
    except Exception:
        raise EmbeddingError("Reference tokenizer unavailable. Run src.rag.chunking") from None
    expected = build_chunks(ingest(root), Budget(), encoder)
    if saved != expected:
        raise EmbeddingError("Chunks differ from the reviewed default build. Run src.rag.chunking")
    return describe(expected)


def describe(expected: dict) -> tuple[dict, list[dict]]:
    """Describe a build without treating its contents as authorized for submission."""
    groups = expected["strategies"][STRATEGY]
    chunks = [c for scope in SCOPES for c in groups[scope]]
    if len({c["chunk_id"] for c in chunks}) != len(chunks):
        raise EmbeddingError("Duplicate chunk identity")
    for chunk in chunks:
        if chunk["classification"] != "public-training":
            raise EmbeddingError("Unapproved document classification")
        validate_text(chunk["prefix"] + chunk["text"])

    manifest = {
        "provider": "mistral",
        "model": MODEL,
        "dimensions": DIMENSIONS,
        "normalization": "as_returned",
        "strategy": STRATEGY,
        "chunking_version": expected["chunking_version"],
        "encoding": expected["encoding"],
        "budget": expected["budget"],
        "as_of": expected["as_of"],
        "source_sha256": hashlib.sha256(json.dumps(groups, sort_keys=True).encode()).hexdigest(),
    }
    return manifest, chunks


def metadata(chunk: dict) -> dict:
    # Text remains available locally by chunk_id in chunks.json.
    return {k: v for k, v in chunk.items() if k not in {"prefix", "text"}}


def restore(path: Path, manifest: dict, chunks: list[dict]) -> dict | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_bytes())
        if data["manifest"] != manifest:
            return None
        rows = data["active"] + data["archived"]
        if not 0 < len(rows) <= len(chunks) or data["returned_model"] not in MODEL_IDS:
            raise ValueError
        if data["status"] != ("ready" if len(rows) == len(chunks) else "partial"):
            raise ValueError
        tokens = data["prompt_tokens"]
        if tokens is not None and (type(tokens) is not int or tokens < 0):
            raise ValueError
        for scope in SCOPES:
            for row in data[scope]:
                if row["status"] != scope:
                    raise ValueError
        for row, chunk in zip(rows, chunks):
            validate_vector(row["embedding"])
            if {k: v for k, v in row.items() if k != "embedding"} != metadata(chunk):
                raise ValueError
        return data
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError, EmbeddingError):
        raise EmbeddingError("Invalid local embeddings. Inspect the cache before resuming") from None


def load_corpus(path: Path = OUTPUT, *, chunks_path: Path = CHUNKS) -> tuple[dict, list[dict]]:
    """Return the complete bundle and the exact reviewed chunks it represents."""
    if not path.is_file() or path.name.endswith(".partial.json"):
        raise EmbeddingError("Complete embeddings.json required")
    manifest, chunks = prepare(chunks_path)
    data = restore(path, manifest, chunks)
    if data is None or data["status"] != "ready":
        raise EmbeddingError("Embedding bundle is incomplete or out of date")
    return data, chunks


def load_complete(path: Path = OUTPUT) -> dict:
    return load_corpus(path)[0]


def embedding_key() -> str:
    """Use the same embedding configuration for indexing and searching."""
    settings = dotenv_values(SERVICE / ".env", interpolate=False)
    provider = os.getenv("EMBEDDING_PROVIDER", settings.get("EMBEDDING_PROVIDER", "mistral"))
    model = os.getenv("EMBEDDING_MODEL", settings.get("EMBEDDING_MODEL", MODEL))
    if provider != "mistral" or model not in (MODEL, PINNED_MODEL):
        raise EmbeddingError("Use Mistral Embed with the supported model family or pinned version")
    return (os.getenv("MISTRAL_API_KEY") or settings.get("MISTRAL_API_KEY") or "").strip()


def batch_inputs(chunks, start):
    # Validate the first result before committing the rest of the corpus to the API.
    limit = MAX_BATCH_SIZE if start else 1
    inputs = []
    size = 0
    for chunk in chunks[start:start + limit]:
        text = chunk["prefix"] + chunk["text"]
        length = validate_text(text)
        if size + length > MAX_BATCH_BYTES:
            break
        inputs.append(text)
        size += length
    return inputs


def run(*, mode="plan", output=OUTPUT, path=CHUNKS, root=LIBRARY, transport=None) -> dict:
    """Resume only validated batches for this exact corpus, configuration and model."""
    if mode not in {"plan", "probe", "live"}:
        raise EmbeddingError("Unknown embedding mode")
    manifest, chunks = prepare(path, root)
    pending = output.with_suffix(".partial.json")
    data = restore(output, manifest, chunks) or restore(pending, manifest, chunks)
    if data is None:
        data = {
            "status": "partial", "manifest": manifest, "returned_model": None,
            "prompt_tokens": 0, "active": [], "archived": [],
        }
    completed = len(data["active"]) + len(data["archived"])
    if data["status"] == "partial" and data["returned_model"] == MODEL:
        raise EmbeddingError("Unversioned partial build. Preserve it separately before starting a pinned build")
    request_model = data["returned_model"] or PINNED_MODEL
    report = {
        "mode": mode,
        "model": request_model,
        "dimensions": DIMENSIONS,
        "active": sum(c["status"] == "active" for c in chunks),
        "archived": sum(c["status"] == "archived" for c in chunks),
        "max_input_bytes": max(validate_text(c["prefix"] + c["text"]) for c in chunks),
        "cached": completed,
        "generated": 0,
        "requests": 0,
        "reported_prompt_tokens": None,
    }
    target = 1 if mode == "probe" else len(chunks)
    if mode == "plan" or completed >= target:
        return report

    key = embedding_key()
    usage = 0
    with httpx.Client(transport=transport, trust_env=False) as client:
        while completed < target:
            inputs = batch_inputs(chunks, completed)
            batch = embed_batch(client, key, inputs, model=request_model)
            data["returned_model"] = batch.model
            if batch.prompt_tokens is None:
                data["prompt_tokens"] = usage = None
            else:
                if data["prompt_tokens"] is not None:
                    data["prompt_tokens"] += batch.prompt_tokens
                if usage is not None:
                    usage += batch.prompt_tokens

            for vector in batch.vectors:
                chunk = chunks[completed]
                data[chunk["status"]].append({**metadata(chunk), "embedding": vector})
                completed += 1
            report["requests"] += 1
            report["generated"] += len(inputs)
            if completed == len(chunks):
                data["status"] = "ready"
                publish_snapshot(output, data)
                pending.unlink(missing_ok=True)
            else:
                publish_snapshot(pending, data)
    report["reported_prompt_tokens"] = usage
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--probe", action="store_true", help="Send just the first passage if missing")
    modes.add_argument("--live", action="store_true", help="Generate missing vectors using Mistral credits")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    mode = "live" if args.live else "probe" if args.probe else "plan"
    try:
        print(json.dumps(run(mode=mode), indent=2))
    except (IngestionError, ChunkingError, EmbeddingError) as exc:
        print(f"Embeddings unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Local file error. Check usage and the last saved batch before resuming.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
