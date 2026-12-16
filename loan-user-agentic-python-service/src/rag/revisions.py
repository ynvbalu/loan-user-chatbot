"""Read one immutable local policy revision and its corresponding collection."""

import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path

from .embeddings import OUTPUT, EmbeddingError
from .qdrant import POLICIES

HOME = OUTPUT.parent


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def active_revision(home: Path) -> str | None:
    try:
        revision = json.loads((home / "active.json").read_bytes())["revision"]
        if isinstance(revision, str) and re.fullmatch("[a-f0-9]{64}", revision):
            return revision
    except FileNotFoundError:
        return None  # Original, unversioned installation
    except (KeyError, TypeError, ValueError, OSError):
        pass
    raise EmbeddingError("Invalid active revision. Check the policy installation")


def folder(home: Path, revision: str | None) -> Path:
    return home / "revisions" / revision if revision else home


def collection(revision: str | None):
    return replace(POLICIES, name=f"{POLICIES.name}_{revision}") if revision else POLICIES


def verify_bundle(directory: Path, revision: str, bundle: dict) -> None:
    try:
        seal = json.loads((directory / "ready.json").read_bytes())
        if digest(bundle["manifest"]) == revision and seal == {"sha256": digest(bundle)}:
            return
    except (OSError, ValueError, TypeError, KeyError):
        pass
    raise EmbeddingError("Invalid revision or bundle checksum")
