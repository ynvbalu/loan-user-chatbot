"""Compare fixed and section-aware windows over the validated W2.2 library."""

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import tiktoken

from .ingestion import LIBRARY, SNAPSHOT, IngestionError, ingest, publish_snapshot
from .evidence import table_ranges

OUTPUT = SNAPSHOT.with_name("chunks.json")
CHUNKING_VERSION = 1
STRATEGIES = ("fixed", "section_aware")
REFERENCE_ENCODING = "o200k_base"


class ChunkingError(ValueError):
    """The requested configuration cannot preserve the input safely."""


def offline_encoder():
    # tiktoken otherwise attempts a download (or removes a corrupt cache on read).
    default = os.path.join(tempfile.gettempdir(), "data-gym-cache")
    cache = os.getenv("TIKTOKEN_CACHE_DIR", os.getenv("DATA_GYM_CACHE_DIR", default))
    url = f"https://openaipublic.blob.core.windows.net/encodings/{REFERENCE_ENCODING}.tiktoken"
    expected = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
    try:
        path = Path(cache) / hashlib.sha1(url.encode()).hexdigest()
        if cache and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            return tiktoken.get_encoding(REFERENCE_ENCODING)
    except OSError:
        pass
    raise ChunkingError("Verified local o200k_base tokenizer required. Check the cache before preview")


@dataclass(frozen=True)
class Budget:
    max_tokens: int = 160
    overlap: int = 24
    reserved: int = 2

    def __post_init__(self):
        if self.reserved < 0 or not 0 <= self.overlap < self.max_tokens - self.reserved:
            raise ChunkingError("Allow room for text after overlap and reserved tokens")


def _boundary(text: str, pos: int) -> str:
    if pos == 0:
        return "token"
    if pos == len(text):
        return "section_end"
    if text.endswith("\n\n", 0, pos):
        return "paragraph"
    if text.endswith("|\n", 0, pos):
        return "row"
    if text.endswith((".\n", "?\n", "!\n"), 0, pos):
        return "sentence"
    if text[pos - 1] == "\n":
        return "line"
    if text[pos - 1] in ".?!" and text[pos].isspace():
        # Do not detach a numbered list marker from the instruction that follows.
        if pos < 2 or not text[pos - 2].isdigit():
            return "sentence"
    if text[pos - 1].isspace() or text[pos].isspace():
        return "word"
    return "token"


def _preferred_end(text, offsets, first, last):
    """Prefer complete paragraphs, then individual lines or sentences, then words."""
    order = {"paragraph": 6, "row": 5, "sentence": 4, "line": 3, "word": 2, "token": 1}
    return max(range(first, last + 1), key=lambda i: (order[_boundary(text, offsets[i])], i))


def _overlap_start(text, offsets, start, end, limit, strategy, count):
    """Advance even when UTF-8 characters span tokens or a row exceeds the overlap."""
    stop = offsets[end]
    row_end = text.endswith("|\n", 0, stop)
    for index in range(max(start + 1, end - limit), end):
        pos = offsets[index]
        if pos <= offsets[start]:
            continue
        if strategy == "section_aware":
            if row_end and text[pos - 1] != "\n":
                continue
            if _boundary(text, pos) == "token":
                continue
        if count(text[pos:stop]) <= limit:
            return index
    return end


def _windows(text: str, prefix: str, strategy: str, budget: Budget, encoder: tiktoken.Encoding):
    """Yield exact character spans. Recount with the heading after each boundary change."""
    if strategy not in STRATEGIES or not text.strip():
        raise ChunkingError("Unknown split strategy or empty section")

    def count(value):
        return len(encoder.encode_ordinary(value))

    capacity = budget.max_tokens - budget.reserved - count(prefix)
    if capacity <= budget.overlap:
        raise ChunkingError("Heading and overlap leave no room for new content")

    # Several tokens can represent a single Unicode character. Slice the original
    # string at character offsets instead of decoding potentially incomplete bytes.
    _, offsets = encoder.decode_with_offsets(encoder.encode_ordinary(text))
    offsets.append(len(text))
    start = previous = 0
    while offsets[previous] < len(text):
        end = min(start + capacity, len(offsets) - 1)
        while end > previous:
            if strategy == "section_aware" and offsets[end] < len(text):
                first = max(previous + 1, start + (end - start + 1) // 2)
                end = _preferred_end(text, offsets, first, end)
            body = text[offsets[start]:offsets[end]]
            tokens = count(prefix + body)
            if offsets[end] > offsets[previous] and tokens + budget.reserved <= budget.max_tokens:
                break
            end -= 1
        else:
            if start < previous:
                start = previous  # Drop optional overlap before failing a tight budget.
                continue
            raise ChunkingError("A character cannot fit alongside the section heading")

        yield {
            "start": offsets[start],
            "end": offsets[end],
            "text": body,
            "token_count": tokens,
            "overlap_tokens": count(text[offsets[start]:offsets[previous]]),
            "boundary": _boundary(text, offsets[end]),
        }

        start = _overlap_start(text, offsets, start, end, budget.overlap, strategy, count)
        previous = end


def split_section(text: str, prefix: str, strategy: str, budget: Budget, encoder: tiktoken.Encoding):
    """Keep fitting tables together and never clip a workload row under its header."""
    windows = list(_windows(text, prefix, strategy, budget, encoder))
    if strategy == "fixed" or len(windows) == 1:
        yield from windows
        return

    def fits(block):
        return len(encoder.encode_ordinary(prefix + block)) + budget.reserved <= budget.max_tokens

    fitting = []
    reflow = False
    for a, rows_end, b in table_ranges(text):
        block = text[a:b]
        if not fits(block):
            if not re.search(r"\brole\b", block.splitlines()[0], re.I):
                continue
            # An oversized table can expose a partial row or the first sentence
            # of a longer exception. Leave all notes out when they cannot fit
            # together. A marked row without its note cannot supply a limit.
            b = a
            for line in text[a:rows_end].splitlines(keepends=True):
                if not fits(text[a:b + len(line)]):
                    break
                b += len(line)
            if b == a:
                continue
            reflow = True
        fitting.append((a, b))
    if not reflow and all(any(w["start"] <= a and b <= w["end"] for w in windows) for a, b in fitting):
        yield from windows
        return
    # Avoid indexing a separator on its own if either neighbor has room.
    for i in range(1, len(fitting)):
        left, end = fitting[i - 1]
        start, right = fitting[i]
        if end < start and not text[end:start].strip():
            if fits(text[left:start]):
                fitting[i - 1] = (left, start)
            elif fits(text[end:right]):
                fitting[i] = (end, right)
    # Keep exact offsets and the original heading. Never duplicate a header or
    # invent a continuation from a different page. Overlap is optional at a table.
    cuts = sorted({0, len(text), *(pos for pair in fitting for pos in pair)})
    for start, stop in zip(cuts, cuts[1:]):
        fragment = text[start:stop]
        if (start, stop) in fitting or not fragment.strip():
            count = len(encoder.encode_ordinary(prefix + fragment))
            if count + budget.reserved > budget.max_tokens:
                raise ChunkingError("Table spacing exceeds the token budget")
            yield {"start": start, "end": stop, "text": fragment, "token_count": count,
                   "overlap_tokens": 0, "boundary": _boundary(text, stop)}
            continue
        for part in _windows(fragment, prefix, strategy, budget, encoder):
            end = start + part["end"]
            yield {**part, "start": start + part["start"], "end": end, "boundary": _boundary(text, end)}


def _chunks(doc, strategy, budget, encoder):
    metadata = {key: doc.get(key) for key in (
        "document_id", "version", "title", "department", "status", "classification",
        "language", "basis", "effective_from", "effective_until", "path", "sha256",
    )}
    for section in doc["sections"]:
        heading = section["heading"]
        number = section["section"]
        prefix = f'{doc["document_id"]} v{doc["version"]} | {doc["title"]}\n{number} {heading}\n'
        for span in split_section(section["text"], prefix, strategy, budget, encoder):
            chunk = {
                **metadata, **span, "section": number, "page": section["page"],
                "heading": heading, "prefix": prefix, "strategy": strategy,
            }
            identity = json.dumps(chunk, sort_keys=True, ensure_ascii=False).encode()
            yield {"chunk_id": hashlib.sha256(identity).hexdigest(), **chunk}


def build_chunks(snapshot: dict, budget: Budget, encoder: tiktoken.Encoding) -> dict:
    """Build both comparisons from one ingestion result without reading answer labels."""
    if snapshot.get("status") != "ready" or not snapshot.get("active"):
        raise ChunkingError("A fresh library with active sources is required")
    result = {
        "status": "ready",
        "as_of": snapshot["as_of"],
        "chunking_version": CHUNKING_VERSION,
        "encoding": encoder.name,
        "budget": asdict(budget),
        "strategies": {},
    }
    for strategy in STRATEGIES:
        groups = {}
        for status in ("active", "archived"):
            groups[status] = [
                chunk
                for _, doc in sorted(snapshot[status].items())
                for chunk in _chunks(doc, strategy, budget, encoder)
            ]
        result["strategies"][strategy] = groups
    return result


def refresh_chunks(
    budget: Budget, encoder: tiktoken.Encoding, root: Path = LIBRARY, output: Path = OUTPUT
) -> dict:
    """Revalidate reviewed sources, then replace both strategies together."""
    try:
        result = build_chunks(ingest(root), budget, encoder)
    except (IngestionError, ChunkingError):
        publish_snapshot(output, {"status": "unavailable"})
        raise
    publish_snapshot(output, result)
    report = {}
    for name, groups in result["strategies"].items():
        rows = groups["active"] + groups["archived"]
        report[name] = {
            "active": len(groups["active"]),
            "archived": len(groups["archived"]),
            "max_tokens_with_reserve": max(c["token_count"] for c in rows) + budget.reserved,
            "total_overlap_tokens": sum(c["overlap_tokens"] for c in rows),
            "hard_breaks": sum(c["boundary"] == "token" for c in rows),
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-tokens", type=int, default=Budget.max_tokens)
    parser.add_argument("--overlap", type=int, default=Budget.overlap)
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        encoder = tiktoken.get_encoding(REFERENCE_ENCODING)
    except Exception:
        print("Reference tokenizer unavailable. Check the local tiktoken cache.", file=sys.stderr)
        return 1
    try:
        report = refresh_chunks(Budget(args.max_tokens, args.overlap), encoder)
    except (IngestionError, ChunkingError) as exc:
        print(f"Chunks unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Refresh failed. Treat any prior chunks as stale.", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
