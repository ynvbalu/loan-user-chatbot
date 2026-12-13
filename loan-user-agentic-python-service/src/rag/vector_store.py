"""Provider-independent checks for the policy vector collection."""

from dataclasses import dataclass
from typing import Protocol


class VectorStoreError(Exception):
    """A diagnostic safe to display without credentials, URLs or server replies."""


@dataclass(frozen=True)
class CollectionSpec:
    name: str
    dimensions: int
    distance: str
    metadata: dict[str, str]


@dataclass(frozen=True)
class CollectionInfo:
    dimensions: int
    distance: str
    metadata: dict
    healthy: bool
    points: int | None


class VectorStore(Protocol):
    """A provider adapter handles one logical collection for this application."""

    spec: CollectionSpec

    def inspect(self) -> CollectionInfo | None:
        """Return None only when the collection does not exist."""
        ...

    def create(self) -> None:
        """Create an absent collection without replacing an existing one."""
        ...


def check_collection(store: VectorStore, *, create: bool = False) -> CollectionInfo:
    expected = store.spec
    info = store.inspect()
    if info is None and create:
        store.create()
        info = store.inspect()
    if info is None:
        raise VectorStoreError("Collection not found. Verify the cluster before using --create")
    if info.dimensions != expected.dimensions or info.distance != expected.distance:
        raise VectorStoreError("Incompatible vector dimensions or distance metric")
    if any(info.metadata.get(k) != v for k, v in expected.metadata.items()):
        raise VectorStoreError("Missing or incompatible embedding or chunking metadata")
    if not info.healthy:
        raise VectorStoreError("Collection is not ready. Check its health before proceeding")
    return info
