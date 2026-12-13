"""Provider-independent checks for the policy vector collection."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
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


@dataclass(frozen=True)
class VectorPoint:
    id: str
    vector: list[float] = field(repr=False)
    payload: dict


@dataclass(frozen=True)
class ScoredPoint:
    id: str
    score: float
    payload: dict


class SearchStore(VectorStore, Protocol):
    """Rank only the point IDs selected by trusted policy metadata."""

    def search(self, vector: list[float], allowed_ids: Sequence[str], limit: int) -> list[ScoredPoint]:
        ...


class PointStore(VectorStore, Protocol):
    """Additional operations needed to reconcile a small policy index."""

    def scan(self) -> Iterator[VectorPoint]:
        """Read all point IDs, vectors and metadata including historical revisions."""
        ...

    def insert_missing(self, points: Sequence[VectorPoint]) -> None:
        """Insert only absent IDs. Never replace existing points."""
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
