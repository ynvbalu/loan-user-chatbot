"""Qdrant Cloud adapter and command to check or provision the policy collection."""

import argparse
import json
import os
import re
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

import httpx
from dotenv import dotenv_values

from .chunking import CHUNKING_VERSION
from .embeddings import STRATEGY
from .mistral_embeddings import DIMENSIONS, MODEL
from .vector_store import (
    CollectionInfo, CollectionSpec, ScoredPoint, VectorPoint, VectorStoreError, check_collection,
)

SERVICE = Path(__file__).resolve().parents[2]
POLICIES = CollectionSpec(
    name="loan_policies",
    dimensions=DIMENSIONS,
    distance="cosine",
    metadata={
        "schema_version": "1",
        "embedding_provider": "mistral",
        "embedding_model": MODEL,
        "chunking_version": str(CHUNKING_VERSION),
        "strategy": STRATEGY,
    },
)
# Only send the database key to a cluster endpoint, never a console or redirect URL.
CLOUD_ENDPOINT = re.compile(
    r"https://(?:[a-z0-9][a-z0-9-]*\.)+cloud\.qdrant\.io(?::(?:443|6333))?/?",
    re.IGNORECASE | re.ASCII,
)


class QdrantStore:
    """Qdrant Cloud adapter for a single unnamed dense vector per point."""

    def __init__(self, client: httpx.Client, spec: CollectionSpec):
        self.client = client
        self.spec = spec
        self.path = "/collections/" + spec.name

    def _request(self, method: str, *, path: str | None = None, **kwargs) -> httpx.Response:
        try:
            response = self.client.request(method, path or self.path, follow_redirects=False, **kwargs)
        except httpx.TimeoutException:
            raise VectorStoreError("Qdrant timed out. Run a read-only check before retrying") from None
        except httpx.HTTPError:
            raise VectorStoreError("Qdrant connection failed. Check cluster availability") from None
        if response.status_code in (401, 403):
            raise VectorStoreError("Qdrant denied access. Check the database key and permissions")
        if response.status_code == 429:
            raise VectorStoreError("Qdrant rate limit reached. Wait before retrying")
        return response

    def inspect(self) -> CollectionInfo | None:
        response = self._request("GET")
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise VectorStoreError(f"Collection check failed with HTTP {response.status_code}")
        try:
            body = response.json()
            result = body["result"]
            config = result["config"]
            vectors = config["params"]["vectors"]
            metadata = config.get("metadata") or {}
            points = result.get("points_count")
            if (body["status"] != "ok" or not isinstance(metadata, dict)
                    or type(vectors["size"]) is not int or not isinstance(vectors["distance"], str)
                    or (points is not None and (type(points) is not int or points < 0))):
                raise ValueError
            if vectors.get("datatype") not in (None, "float32") or vectors.get("multivector_config"):
                raise VectorStoreError("Expected one float32 vector per policy passage")
            return CollectionInfo(
                dimensions=vectors["size"],
                distance=vectors["distance"].lower(),
                metadata=metadata,
                healthy=result["status"] == "green",
                points=points,
            )
        except (AttributeError, KeyError, TypeError, ValueError):
            raise VectorStoreError("Unexpected Qdrant collection configuration") from None

    def create(self) -> None:
        response = self._request("PUT", json={
            "vectors": {"size": self.spec.dimensions, "distance": self.spec.distance.capitalize()},
            "metadata": self.spec.metadata,
        })
        # A concurrent creator may have won. The caller always reads the actual schema.
        if response.status_code not in (200, 201, 409):
            raise VectorStoreError(f"Collection creation failed with HTTP {response.status_code}")

    def _result(self, method: str, path: str, **kwargs) -> dict:
        response = self._request(method, path=path, **kwargs)
        if response.status_code != 200:
            raise VectorStoreError(f"Qdrant point operation failed with HTTP {response.status_code}")
        try:
            body = response.json()
            if body["status"] != "ok" or not isinstance(body["result"], dict):
                raise ValueError
            return body["result"]
        except (ValueError, TypeError, KeyError):
            raise VectorStoreError("Invalid Qdrant point response") from None

    def search(self, vector: list[float], allowed_ids: Sequence[str], limit: int) -> list[ScoredPoint]:
        if not allowed_ids:
            return []
        result = self._result("POST", self.path + "/points/query", json={
            "query": vector,
            "filter": {"must": [{"has_id": list(allowed_ids)}]},
            "params": {"exact": True},
            "limit": limit,
            "with_payload": True,
            "with_vector": False,
        })
        rows = result.get("points")
        if not isinstance(rows, list) or len(rows) > limit:
            raise VectorStoreError("Invalid Qdrant search result count")
        matches = []
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                    or not isinstance(row.get("payload"), dict)
                    or type(row.get("score")) not in (float, int)):
                raise VectorStoreError("Malformed Qdrant search result")
            matches.append(ScoredPoint(row["id"], row["score"], row["payload"]))
        return matches

    def scan(self) -> Iterator[VectorPoint]:
        request = {"limit": 32, "with_payload": True, "with_vector": True}
        cursors = set()
        while True:
            page = self._result("POST", self.path + "/points/scroll", json=request)
            if not isinstance(page.get("points"), list) or "next_page_offset" not in page:
                raise VectorStoreError("Incomplete Qdrant scan response")
            for row in page["points"]:
                if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                        or not isinstance(row.get("payload"), dict)
                        or not isinstance(row.get("vector"), list)):
                    raise VectorStoreError("Unexpected point format in the policy collection")
                yield VectorPoint(row["id"], row["vector"], row["payload"])
            offset = page["next_page_offset"]
            if offset is None:
                return
            if not isinstance(offset, str) or not offset or offset in cursors or not page["points"]:
                raise VectorStoreError("Invalid Qdrant scan cursor")
            cursors.add(offset)
            request["offset"] = offset

    def insert_missing(self, points: Sequence[VectorPoint]) -> None:
        # Older servers may ignore update_mode and overwrite an ID created concurrently.
        response = self._request("GET", path="/")
        try:
            version = response.json()["version"]
            match = re.fullmatch(r"(\d+)\.(\d+)\.\d+", version)
            if response.status_code != 200 or not match or tuple(map(int, match.groups())) < (1, 17):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise VectorStoreError("Cannot confirm Qdrant 1.17+ insert-only support") from None
        for start in range(0, len(points), 32):
            batch = [
                {"id": p.id, "vector": p.vector, "payload": p.payload}
                for p in points[start:start + 32]
            ]
            result = self._result(
                "PUT", self.path + "/points", params={"wait": "true"},
                json={"points": batch, "update_mode": "insert_only"},
            )
            if result.get("status") != "completed":
                raise VectorStoreError("Unconfirmed insert. Check the index before resuming")


@contextmanager
def connect(*, transport=None, spec: CollectionSpec = POLICIES) -> Iterator[QdrantStore]:
    settings = dotenv_values(SERVICE / ".env", interpolate=False)

    def setting(name: str) -> str:
        return (os.environ.get(name, settings.get(name)) or "").strip()

    url = setting("QDRANT_URL")
    key = setting("QDRANT_API_KEY")
    if len(url) > 270 or not CLOUD_ENDPOINT.fullmatch(url):
        raise VectorStoreError("Set QDRANT_URL to the HTTPS Qdrant Cloud cluster endpoint")
    if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        raise VectorStoreError("Set QDRANT_API_KEY to a valid database key")

    with httpx.Client(
        base_url=url,
        headers={"api-key": key},
        timeout=httpx.Timeout(20.0, connect=5.0),
        trust_env=False,
        transport=transport,
    ) as client:
        yield QdrantStore(client, spec)


def run(*, create: bool = False, transport=None) -> dict:
    with connect(transport=transport) as store:
        info = check_collection(store, create=create)
    return {
        "collection": POLICIES.name,
        "healthy": info.healthy,
        "dimensions": info.dimensions,
        "distance": info.distance,
        "model": POLICIES.metadata["embedding_model"],
        "points": info.points,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--create", action="store_true", help="Create loan_policies only if absent")
    args = parser.parse_args()
    try:
        print(json.dumps(run(create=args.create), indent=2))
    except VectorStoreError as exc:
        print(f"Policy collection unavailable. {exc}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
