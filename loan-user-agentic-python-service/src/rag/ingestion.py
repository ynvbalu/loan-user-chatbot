"""Explicit, offline refresh of the reviewed library. No agent or provider imports."""

import hashlib
import json
import logging
import re
import sys
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from pypdf import PdfReader

from .manifest import IngestionError, Source, read_manifest

SERVICE = Path(__file__).resolve().parents[2]
LIBRARY = SERVICE / "knowledge_base"
SNAPSHOT = SERVICE / "var" / "knowledge" / "snapshot.json"


def verified_bytes(root: Path, doc: Source) -> bytes:
    path = root / doc.path
    try:
        if path.resolve(strict=True) != path or not path.is_file():
            raise IngestionError("Source must be a regular file inside the library")
        data = path.read_bytes()
    except (OSError, RuntimeError) as exc:
        raise IngestionError("Missing or unreadable source") from exc
    if doc.format == "md":
        data = data.replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != doc.sha256:
        raise IngestionError("Source checksum mismatch")
    return data


def _pages(doc: Source, data: bytes) -> list[str]:
    if doc.format == "md":
        try:
            text = data.decode("utf-8")
        except UnicodeError as exc:
            raise IngestionError("Invalid Markdown encoding") from exc
        if "\x00" in text:
            raise IngestionError("Binary content in Markdown")
        return [text]

    if not data.startswith(b"%PDF-"):
        raise IngestionError("Invalid PDF signature")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted or len(reader.pages) != doc.pages:
            raise IngestionError("Encrypted PDF or wrong page count")
        pages = [page.extract_text() for page in reader.pages]
    except IngestionError:
        raise
    except Exception as exc:
        # Readers can raise codec, stream or PDF-specific errors for broken input.
        raise IngestionError("Cannot extract PDF text") from exc
    if any(not page.strip() for page in pages):
        raise IngestionError("PDF contains a page without selectable text")
    return pages


class DuplicateSection(IngestionError):
    """A reviewed heading occurs more than once in the source."""


def _sections(doc: Source, pages: list[str]) -> list[dict]:
    cover = " ".join(pages[0].split())
    for value in (doc.document_id, "v" + doc.version, doc.title, doc.effective_from.isoformat()):
        if not re.search(r"(?<![\w.-])" + re.escape(value) + r"(?![\w.-])", cover):
            raise IngestionError("Source identity disagrees with manifest")

    # Look for repeated headings across the whole document, even on a page
    # where the manifest does not expect that section.
    labels = {}
    for section in sorted(doc.sections, key=int):
        title = doc.sections[section]
        label = f"{int(section):02} {title}"
        if doc.format == "md":
            label = "## " + label
        elif title == "WORKED EXAMPLE":
            label = title  # Legacy archived editions have an unnumbered final heading.
        labels[label] = section

    seen = set()
    result = []
    for number, page in enumerate(pages, start=1):
        # PDF pages in this collection have complete sections, never split across pages.
        # Keep the line breaks and original Markdown indentation inside each section.
        lines = page.splitlines()
        expected = [s for s in labels.values() if not doc.section_pages or doc.section_pages[s] == number]
        matches = []
        for index, line in enumerate(lines):
            label = " ".join(line.split())
            if label in labels:
                section = labels[label]
                if section in seen:
                    raise DuplicateSection("Duplicate section heading")
                seen.add(section)
                if section in expected:
                    matches.append((index, section))
            elif doc.format == "md" and line.startswith("## "):
                raise IngestionError("Unlisted Markdown heading")
        if [key for _, key in matches] != expected:
            raise IngestionError("Missing or misplaced section heading")

        for i, (start, section) in enumerate(matches):
            stop = matches[i + 1][0] if i + 1 < len(matches) else len(lines)
            text = "\n".join(lines[start + 1:stop]).strip("\n")
            if not text.strip():
                raise IngestionError("Empty section")
            result.append({
                "section": section,
                "heading": doc.sections[section],
                "page": number if doc.format == "pdf" else None,
                "text": text,
            })
    return result


def ingest(root: Path = LIBRARY) -> dict:
    """Rebuild from reviewed bytes only. Keep historical records out of current results."""
    try:
        root = root.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise IngestionError("Knowledge directory unavailable") from exc
    manifest = read_manifest(root)
    snapshot = {
        "status": "ready",
        "collection": manifest.collection,
        "as_of": manifest.as_of.isoformat(),
        "active": {},
        "archived": {},
    }
    for doc in manifest.documents:
        revision = f"{doc.document_id}@{doc.version}"
        try:
            data = verified_bytes(root, doc)
            sections = _sections(doc, _pages(doc, data))
        except DuplicateSection as exc:
            raise DuplicateSection(f"{revision} - {exc}") from exc
        except IngestionError as exc:
            raise IngestionError(f"{revision} - {exc}") from exc
        snapshot[doc.status][revision] = {
            **doc.model_dump(mode="json", exclude={"sections", "section_pages"}, exclude_none=True),
            "sections": sections,
        }
    return snapshot


def publish_snapshot(path: Path, snapshot: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Windows requires a closed file for replacement. Keep it on the same volume.
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True).encode())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _previous(path: Path) -> dict:
    # Previous data only informs the change report. Never reuse it as evidence.
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(old, dict) and old.get("status") == "ready":
            if isinstance(old.get("active"), dict) and isinstance(old.get("archived"), dict):
                return old["active"] | old["archived"]
    except (OSError, ValueError):
        pass
    return {}


def refresh(root: Path = LIBRARY, output: Path = SNAPSHOT) -> dict:
    """Replace the entire snapshot, invalidating prior evidence on a failed import."""
    try:
        snapshot = ingest(root)
    except IngestionError:
        publish_snapshot(output, {"status": "unavailable"})
        raise
    before = _previous(output)
    after = snapshot["active"] | snapshot["archived"]
    publish_snapshot(output, snapshot)
    return {
        "active": len(snapshot["active"]),
        "archived": len(snapshot["archived"]),
        "sections": sum(len(record["sections"]) for record in after.values()),
        "added": len(after.keys() - before.keys()),
        "changed": sum(before[key] != after[key] for key in after.keys() & before.keys()),
        "removed": len(before.keys() - after.keys()),
    }


def main() -> int:
    # Keep third-party parser diagnostics and raw source content off the console.
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(refresh()))
    except IngestionError as exc:
        print(f"Knowledge unavailable. {exc}.", file=sys.stderr)
        return 1
    except OSError:
        print("Refresh failed. Treat any prior snapshot as stale.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
