"""Preview or apply a complete, reviewed policy index without calling an LLM."""

import argparse
import json
import logging
import math
import sys
from uuid import NAMESPACE_URL, uuid5

from .chunking import ChunkingError
from .embeddings import SCOPES, load_complete
from .ingestion import IngestionError
from .mistral_embeddings import EmbeddingError
from .qdrant import connect
from .revisions import HOME, active_revision
from .vector_store import PointStore, VectorPoint, VectorStoreError, check_collection


def policy_points(bundle: dict) -> dict[str, VectorPoint]:
    """Use the same point identity across retries. Keep passage text on the machine."""
    manifest = bundle["manifest"]
    points = {}
    for scope in SCOPES:
        for row in bundle[scope]:
            point_id = str(uuid5(NAMESPACE_URL, "urn:loan-policies:" + row["chunk_id"]))
            if point_id in points:
                raise EmbeddingError("Duplicate policy point")
            payload = {key: value for key, value in row.items() if key != "embedding"}
            payload.update(
                embedding_provider=manifest["provider"],
                embedding_model=manifest["model"],
                returned_model=bundle["returned_model"],
                chunking_version=manifest["chunking_version"],
                source_sha256=manifest["source_sha256"],
                as_of=manifest["as_of"],
            )
            points[point_id] = VectorPoint(point_id, row["embedding"], payload)
    return points


def unit_direction(vector: list[float]) -> list[float]:
    # Cosine stores can return normalized float32 values rather than the original doubles.
    try:
        if not all(type(x) in (float, int) for x in vector):
            raise ValueError
        norm = math.hypot(*vector)
        if not math.isfinite(norm) or norm == 0:
            raise ValueError
        return [x / norm for x in vector]
    except (OverflowError, ValueError):
        raise VectorStoreError("Invalid vector in policy collection") from None


def _verified_ids(store: PointStore, expected: dict[str, VectorPoint]) -> set[str]:
    found = set()
    for actual in store.scan():
        wanted = expected.get(actual.id)
        if wanted is None or actual.id in found:
            raise VectorStoreError("Unexpected or duplicate point. Review the collection before indexing")
        if actual.payload != wanted.payload:
            raise VectorStoreError("Stored policy metadata or model differs from the current bundle")
        if (len(actual.vector) != store.spec.dimensions
                or math.dist(unit_direction(actual.vector), unit_direction(wanted.vector)) > 1e-5):
            raise VectorStoreError("Stored vector differs from the current embedding")
        found.add(actual.id)
    return found


def reconcile(store: PointStore, bundle: dict, *, apply: bool = False) -> dict:
    """Preflight the entire collection before any write. Resume from verified points."""
    if bundle.get("status") != "ready" or not bundle.get("active"):
        raise EmbeddingError("A complete policy bundle is required")
    manifest = bundle["manifest"]
    spec = store.spec
    if (manifest["dimensions"] != spec.dimensions or spec.distance != "cosine"
            or manifest["model"] != spec.metadata.get("embedding_model")
            or manifest["provider"] != spec.metadata.get("embedding_provider")
            or manifest["strategy"] != spec.metadata.get("strategy")
            or str(manifest["chunking_version"]) != spec.metadata.get("chunking_version")):
        raise VectorStoreError("Embedding bundle and collection configuration are incompatible")
    expected = policy_points(bundle)
    check_collection(store)
    found = _verified_ids(store, expected)
    missing = [point for key, point in expected.items() if key not in found]
    submitted = 0
    if missing and apply:
        store.insert_missing(missing)
        submitted = len(missing)
        found = _verified_ids(store, expected)
        if len(found) != len(expected):
            raise VectorStoreError("Index verification incomplete. Run a read-only preview before resuming")
    return {
        "collection": store.spec.name,
        "mode": "apply" if apply else "preview",
        "active": len(bundle["active"]),
        "archived": len(bundle["archived"]),
        "submitted": submitted,
        "verified": len(found),
        "missing": len(expected) - len(found),
        "complete": len(found) == len(expected),
    }


def run(*, apply: bool = False, transport=None) -> dict:
    if active_revision(HOME):
        raise EmbeddingError("A versioned index is active. Use src.rag.refresh")
    bundle = load_complete()
    with connect(transport=transport) as store:
        return reconcile(store, bundle, apply=apply)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--apply", action="store_true", help="Insert missing vectors and verify the index")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(run(apply=args.apply), indent=2))
    except (IngestionError, ChunkingError, EmbeddingError, VectorStoreError) as exc:
        print(f"Policy index unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Cannot read local policy files. Check the current build.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
