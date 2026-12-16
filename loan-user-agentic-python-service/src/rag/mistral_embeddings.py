"""Mistral text embeddings. Independent of the chat provider and LangChain startup."""

import math
from dataclasses import dataclass

import httpx

ENDPOINT = "https://api.mistral.ai/v1/embeddings"
MODEL = "mistral-embed"  # Family stored in existing manifests and collection metadata.
PINNED_MODEL = "mistral-embed-2312"
MODEL_IDS = {MODEL, PINNED_MODEL, "mistral-embed-23-12"}
DIMENSIONS = 1024

# Application limits in UTF-8 bytes, deliberately below the model's 8K context.
# These are conservative guards. Only the API reports actual Mistral token usage.
MAX_INPUT_BYTES = 2048
MAX_BATCH_BYTES = 7600
MAX_BATCH_SIZE = 16


class EmbeddingError(Exception):
    """Only safe, local diagnostic messages may reach the console."""


@dataclass(frozen=True)
class EmbeddingBatch:
    model: str
    vectors: list[list[float]]
    prompt_tokens: int | None


def validate_vector(vector) -> None:
    if not isinstance(vector, list) or len(vector) != DIMENSIONS:
        raise EmbeddingError("Unexpected embedding dimensions")
    if not all(type(x) in (int, float) and math.isfinite(x) for x in vector) or not any(vector):
        raise EmbeddingError("Invalid embedding values")


def validate_text(text: str) -> int:
    size = len(text.encode("utf-8"))
    if not text.strip() or size > MAX_INPUT_BYTES:
        raise EmbeddingError("Empty or oversized passage. Rebuild smaller chunks")
    return size


def _parse(payload: dict, expected: int) -> EmbeddingBatch:
    model = payload["model"]
    rows = payload["data"]
    if model not in MODEL_IDS or not isinstance(rows, list) or len(rows) != expected:
        raise EmbeddingError("Unexpected embedding model or response count")
    vectors = {}
    for row in rows:
        index = row["index"]
        if type(index) is not int or not 0 <= index < expected or index in vectors:
            raise EmbeddingError("Invalid embedding response index")
        validate_vector(row["embedding"])
        vectors[index] = row["embedding"]
    tokens = payload.get("usage", {}).get("prompt_tokens")
    if tokens is not None and (type(tokens) is not int or tokens < 0):
        raise EmbeddingError("Invalid embedding usage")
    return EmbeddingBatch(model, [vectors[i] for i in range(expected)], tokens)


def embed_batch(client: httpx.Client, key: str, inputs: list[str], *, model: str = PINNED_MODEL) -> EmbeddingBatch:
    """Send only approved passage strings. Never replay a possibly billed request."""
    if model not in MODEL_IDS:
        raise EmbeddingError("Unsupported embedding model")
    if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        raise EmbeddingError("Set MISTRAL_API_KEY in the service environment")
    if not 1 <= len(inputs) <= MAX_BATCH_SIZE or sum(map(validate_text, inputs)) > MAX_BATCH_BYTES:
        raise EmbeddingError("Invalid embedding batch size")
    try:
        response = client.post(
            ENDPOINT,
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "input": inputs, "encoding_format": "float"},
            timeout=httpx.Timeout(30.0, connect=10.0),
            follow_redirects=False,
        )
    except httpx.TimeoutException:
        raise EmbeddingError("Mistral timed out. Check usage before resuming") from None
    except httpx.HTTPError:
        raise EmbeddingError("Mistral connection failed. Check usage before resuming") from None
    if response.status_code != 200:
        raise EmbeddingError(f"Mistral returned HTTP {response.status_code}. No automatic retry")
    try:
        batch = _parse(response.json(), len(inputs))
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        raise EmbeddingError("Malformed Mistral embedding response") from None
    if batch.model != model:
        raise EmbeddingError("Mistral model changed. Refusing to mix vector spaces")
    return batch
