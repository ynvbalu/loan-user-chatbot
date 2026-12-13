"""Check the Qdrant Cloud policy collection. Only --create permits provisioning."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values

from .chunking import CHUNKING_VERSION
from .embeddings import STRATEGY
from .mistral_embeddings import DIMENSIONS, MODEL
from .vector_store import CollectionInfo, CollectionSpec, VectorStoreError, check_collection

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

    def _request(self, method: str, **kwargs) -> httpx.Response:
        try:
            response = self.client.request(method, self.path, follow_redirects=False, **kwargs)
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


def run(*, create: bool = False, transport=None) -> dict:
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
        info = check_collection(QdrantStore(client, POLICIES), create=create)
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
