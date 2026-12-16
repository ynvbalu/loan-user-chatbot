"""Preview an incremental policy refresh, or publish the exact reviewed plan."""

import argparse
import json
import logging
import os
import sys
import tempfile
from contextlib import contextmanager
from hashlib import sha1, sha256
from pathlib import Path

import httpx
import tiktoken

from . import embeddings, revisions
from .chunking import REFERENCE_ENCODING, Budget, ChunkingError, build_chunks
from .embeddings import batch_inputs, describe, restore
from .indexing import reconcile
from .ingestion import LIBRARY, IngestionError, ingest, publish_snapshot
from .mistral_embeddings import MODEL, PINNED_MODEL, EmbeddingError, embed_batch, validate_vector
from .qdrant import connect
from .revisions import digest, folder, verify_bundle
from .vector_store import VectorStoreError, check_collection


def offline_encoder():
    # tiktoken otherwise attempts a download (or removes a corrupt cache on read).
    default = os.path.join(tempfile.gettempdir(), "data-gym-cache")
    cache = os.getenv("TIKTOKEN_CACHE_DIR", os.getenv("DATA_GYM_CACHE_DIR", default))
    url = f"https://openaipublic.blob.core.windows.net/encodings/{REFERENCE_ENCODING}.tiktoken"
    expected = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
    try:
        if cache and sha256((Path(cache) / sha1(url.encode()).hexdigest()).read_bytes()).hexdigest() == expected:
            return tiktoken.get_encoding(REFERENCE_ENCODING)
    except OSError:
        pass
    raise EmbeddingError("Verified local o200k_base tokenizer required. Check the cache before preview")


def _saved(directory, revision):
    """Validate old rows against their own snapshot. Never send saved text to Mistral."""
    try:
        build = json.loads((directory / "chunks.json").read_bytes())
        manifest, chunks = describe(build)
        bundle = restore(directory / "embeddings.json", manifest, chunks)
        if not bundle or bundle["status"] != "ready" or not bundle["active"]:
            raise ValueError
        if revision:
            verify_bundle(directory, revision, bundle)
        return bundle, chunks
    except (KeyError, AttributeError, TypeError, ValueError, OSError):
        raise EmbeddingError("Invalid refresh baseline. Check chunks and complete embeddings") from None


def _input(chunk):
    return sha256((chunk["prefix"] + chunk["text"]).encode("utf-8")).hexdigest()


def _documents(before, after):
    def inventory(rows):
        return {(c["document_id"], c["version"]): c for c in rows}

    old, new = inventory(before), inventory(after)
    common = old.keys() & new.keys()
    edited = {k for k in common if old[k]["sha256"] != new[k]["sha256"]}
    fields = ("title", "status", "effective_from", "effective_until", "department",
              "language", "classification", "basis", "path")
    metadata = {k for k in common - edited if any(old[k][f] != new[k][f] for f in fields)}
    return {
        "added": len(new.keys() - old.keys()), "retired": len(old.keys() - new.keys()),
        "changed": len(edited), "metadata_only": len(metadata),
        "unchanged": len(common - edited - metadata),
        "newly_archived": sum(old[k]["status"] == "active" and new[k]["status"] == "archived" for k in common),
    }


def _changes(before, after):
    # Locations describe churn only. Identity for vector reuse is always the full input.
    def locations(rows):
        return {(c["document_id"], c["version"], c["section"], c["start"]): c for c in rows}

    old, new = locations(before), locations(after)
    same = old.keys() & new.keys()
    unchanged = sum(old[k] == new[k] for k in same)
    changed = sum(_input(old[k]) != _input(new[k]) for k in same)
    return {
        "added": len(new) - len(same), "retired": len(old) - len(same),
        "changed": changed, "unchanged": unchanged,
        "metadata_only": len(same) - changed - unchanged,
    }


def _reuse(bundle, before, manifest, inputs):
    old = bundle["manifest"]
    for field in ("provider", "model", "dimensions", "normalization", "strategy",
                  "chunking_version", "encoding", "budget"):
        if old[field] != manifest[field]:
            return {}, f"incompatible_{field}"
    vectors = {}
    for chunk, row in zip(before, bundle["active"] + bundle["archived"], strict=True):
        key = _input(chunk)
        if key in inputs:
            vectors.setdefault(key, row["embedding"])
    if vectors and inputs.keys() - vectors.keys() and bundle["returned_model"] == MODEL:
        # A floating provider alias cannot establish compatibility with new vectors.
        return {}, "unversioned_model"
    return vectors, None if vectors else "no_matching_inputs"


def _checkpoint(path, identity, keys, model):
    if not path.exists():
        return {}, model, 0
    try:
        saved = json.loads(path.read_bytes())
        data = saved["data"]
        rows = data["vectors"]
        resolved = data["model"]
        usage = data["prompt_tokens"]
        if (saved["sha256"] != digest(data) or data["identity"] != identity
                or resolved != model or resolved == MODEL
                or not isinstance(rows, list) or not 0 < len(rows) <= len(keys)
                or (usage is not None and (type(usage) is not int or usage < 0))):
            raise ValueError
        for vector in rows:
            validate_vector(vector)
        return dict(zip(keys, rows)), resolved, usage
    except (KeyError, TypeError, ValueError, OverflowError):
        raise EmbeddingError("Invalid refresh checkpoint. Inspect before resuming") from None


def _batches(chunks, start):
    while start < len(chunks):
        batch = batch_inputs(chunks, start)
        yield batch
        start += len(batch)


def _generate(path, identity, pending, prior, model, usage, transport):
    if len(prior) == len(pending):
        return model, usage
    key = embeddings.embedding_key()
    with httpx.Client(transport=transport, trust_env=False) as client:
        for texts in _batches(pending, len(prior)):
            result = embed_batch(client, key, texts, model=model)
            usage = None if None in (usage, result.prompt_tokens) else usage + result.prompt_tokens
            for text, vector in zip(texts, result.vectors, strict=True):
                prior[sha256(text.encode()).hexdigest()] = vector
            data = {"identity": identity, "model": model, "prompt_tokens": usage, "vectors": list(prior.values())}
            publish_snapshot(path, {"data": data, "sha256": digest(data)})
    return model, usage


@contextmanager
def _writer(home):
    # OS locks release on process exit, including interrupted refreshes.
    with (home / "refresh.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise EmbeddingError("Another refresh is running or the refresh lock is unavailable") from None
        yield


def run(*, apply=None, home=revisions.HOME, root=LIBRARY, mistral_transport=None, qdrant_transport=None):
    encoder = offline_encoder()
    if apply is None:
        return _refresh(home, root, encoder)
    with _writer(home):
        return _refresh(home, root, encoder, apply, mistral_transport, qdrant_transport)


def _refresh(home, root, encoder, apply=None, mistral_transport=None, qdrant_transport=None):
    current = revisions.active_revision(home)
    old_dir = folder(home, current)
    baseline, before = _saved(old_dir, current)
    build = build_chunks(ingest(root), Budget(), encoder)
    manifest, chunks = describe(build)
    revision = digest(manifest)
    directory = folder(home, revision)
    unchanged = manifest == baseline["manifest"]
    ready = (directory / "ready.json").exists()
    if ready and not unchanged:
        # An earlier verified revision can be restored only against today's reviewed sources.
        source, saved = _saved(directory, revision)
        if saved != chunks:
            raise EmbeddingError("Saved revision does not match reviewed sources")
    elif current and not unchanged and _legacy_matches(home, manifest):
        source, saved = _saved(home, None)
        if saved != chunks:
            raise EmbeddingError("Legacy rollback sources changed")
    else:
        source, saved = baseline, before

    unique = {_input(c): c for c in chunks}
    vectors, reason = _reuse(source, saved, manifest, unique)
    missing = {k: c for k, c in unique.items() if k not in vectors}
    pending = list(missing.values())
    model = source["returned_model"] if vectors else PINNED_MODEL
    identity = digest([revision, list(missing), model])
    checkpoint = directory / "batch.partial.json"
    prior, usage = {}, 0
    if missing:
        prior, model, usage = _checkpoint(checkpoint, identity, list(missing), model)
    report = {
        "mode": "preview",
        "active_revision": current or "legacy", "target_revision": revision,
        "source_model": source["returned_model"], "target_model": model,
        "documents": _documents(before, chunks), "passages": _changes(before, chunks),
        "reusable_passages": sum(_input(c) in vectors for c in chunks),
        "distinct_inputs": len(unique), "checkpoint_inputs": len(prior),
        "inputs_to_embed": len(pending) - len(prior),
        "estimated_reference_tokens": sum(c["token_count"] for c in pending[len(prior):]),
        "estimated_batches": sum(1 for _ in _batches(pending, len(prior))),
        "full_rebuild_reason": reason,
        "staging_points_upper_bound": 0 if unchanged else len(chunks),
    }
    # Bind approval to both revisions and the remaining work, including restart costs.
    report["plan_id"] = digest([report, identity, digest(baseline), digest(source), digest(prior), usage, model])
    if apply is None:
        return report
    if apply != report["plan_id"]:
        raise EmbeddingError("Plan changed. Preview again before applying")
    report["mode"] = "apply"
    if unchanged:
        return {**report, "submitted": 0}

    with connect(transport=qdrant_transport, spec=revisions.collection(revision)) as store:
        check_collection(store, create=True)
        if not ready:
            model, usage = _generate(checkpoint, identity, pending, prior, model, usage, mistral_transport)
            vectors.update(prior)
            source = {"status": "ready", "manifest": manifest, "returned_model": model,
                      "prompt_tokens": usage, "active": [], "archived": []}
            for chunk in chunks:
                row = {**embeddings.metadata(chunk), "embedding": vectors[_input(chunk)]}
                source[chunk["status"]].append(row)
            publish_snapshot(directory / "chunks.json", build)
            publish_snapshot(directory / "embeddings.json", source)
            publish_snapshot(directory / "ready.json", {"sha256": digest(source)})
            source, _ = _saved(directory, revision)
            checkpoint.unlink(missing_ok=True)
        result = reconcile(store, source, apply=True)
    if (not result["complete"] or revisions.active_revision(home) != current
            or build_chunks(ingest(root), Budget(), encoder) != build):
        raise EmbeddingError("Review sources and index before activation")
    publish_snapshot(home / "active.json", {"revision": revision})
    return {**report, "active_revision": revision, "submitted": result["submitted"]}


def _legacy_matches(home, manifest):
    # Only consult the original installation for a rollback to that exact build.
    try:
        return json.loads((home / "embeddings.json").read_bytes())["manifest"] == manifest
    except (KeyError, ValueError, TypeError, FileNotFoundError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--apply", metavar="PLAN_ID", help="May spend credits and create a Qdrant collection")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(apply=args.apply), indent=2))
        return 0
    except (EmbeddingError, IngestionError, ChunkingError, VectorStoreError) as exc:
        print(f"Refresh blocked. {exc}", file=sys.stderr)
    except OSError:
        print("Local refresh files unavailable. Inspect saved work before resuming.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
