"""Offline, review-only intake. No agent, network client or training index imports."""

import argparse
import hashlib
import json
import logging
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin

from pypdf import PdfReader

from .ingestion import SERVICE, IngestionError, publish_snapshot

HOME = SERVICE / "var" / "financial"
CFPB = "https://www.consumerfinance.gov/rules-policy/regulations/1024/"
VA = "https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf"
VA_CAPTURE = "https://web.archive.org/web/20220707225024id_/" + VA


@dataclass(frozen=True)
class Reference:
    identifier: str
    issuer: str
    program: str
    title: str
    url: str
    filename: str
    edition: str
    historical: bool
    reviewed_sha256: str | None
    edition_url: str
    pdf_sha256: str | None = None
    reviewed_on: str = "2026-12-16"
    jurisdiction: str = "US"
    classification: str = "financial-reference"
    permitted_uses: tuple[str, ...] = ("local_review",)


def _regulation(number, title, checksum):
    return Reference(f"CFPB-1024.{number}", "CFPB", "Regulation X", f"§ 1024.{number} {title}.",
                     f"{CFPB}{number}/", f"{number}.html", "2023-04-19", False, checksum,
                     f"{CFPB}versions/{number}/")


CATALOG = (
    _regulation(30, "Scope", "c025c1a8d1b2ce96e17bc10fa3d9863cd5d1e60493ebb7899c8e5a93a780850f"),
    _regulation(31, "Definitions", "8374db65c7fa8e970fe9c4af32bd9233b03cb4f459905aeb2b5a91b8fe5c5a27"),
    _regulation(40, "Continuity of contact", "b3924827d210149062813d575aabb4d908f1f6b0b51ff9e9152b708f068087df"),
    Reference("VA-26-3", "VA", "Loan Guaranty", "VA Manual 26-3, Revised", VA, "va-archive.pdf",
              "2017-06-09", True, "249361c6f85b31d52104822718d6f989de82e5fbf62ce539f025ed2086d0d9c5",
              VA_CAPTURE, "f3d3248eb59f8683b969e809c0076061431652f3eacef28b71de9f91e06cd2c9"),
)


def _clean(text):
    return " ".join(text.split())


class RegulationParser(HTMLParser):
    """Read only labeled CFPB paragraphs. Empty labels wrap expandable commentary."""

    def __init__(self, reference):
        super().__init__()
        self.source = reference
        self.title = None
        self.current = None
        self.ignored = None
        self.subject = None
        self.rows = []
        self.anchors = set()

    def handle_starttag(self, tag, attrs):
        if self.ignored:
            return
        if tag in ("script", "style"):
            self.ignored = tag
            return
        meta = dict(attrs)
        if self.current:
            if tag == "a" and meta.get("href"):
                self.links.append(urljoin(self.source.url, meta["href"]))
            elif tag not in ("strong", "em", "span", "sup"):
                raise IngestionError("Unexpected markup inside regulatory text")
            return
        if tag == "button" and meta.get("data-section"):
            self.subject = _clean(meta["data-section"])
        if tag == "h1":
            if self.title is not None:
                raise IngestionError("Multiple section headings")
        elif tag == "p" and "regdown-block" in meta.get("class", "").split() and meta.get("data-label"):
            self.anchor = meta["data-label"]
            if (self.anchor != meta.get("id") or self.anchor in self.anchors
                    or not re.fullmatch(r"[a-zA-Z0-9-]+", self.anchor)):
                raise IngestionError("Missing or duplicate paragraph anchor")
            self.anchors.add(self.anchor)
        else:
            return
        self.current, self.parts, self.links = tag, [], []

    def handle_data(self, data):
        if self.current and not self.ignored:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored:
                self.ignored = None
            return
        if tag != self.current:
            return
        text = _clean("".join(self.parts))
        self.current = None
        if not text:
            raise IngestionError("Empty heading or paragraph")
        if tag == "h1":
            self.title = text
            return
        comment = "-Interp-" in self.anchor
        if comment and not self.subject:
            raise IngestionError("Missing interpretation heading")
        self.rows.append({
            "anchor": self.anchor, "url": self.source.url + "#" + self.anchor,
            "authority": "official_interpretation" if comment else "regulation",
            "heading": self.subject if comment else self.source.title,
            "text": text, "references": self.links,
        })


def regulation(source, data):
    parser = RegulationParser(source)
    try:
        parser.feed(data.decode("utf-8"))
        parser.close()
    except (UnicodeError, ValueError):
        raise IngestionError("Invalid regulatory HTML") from None
    if parser.current or parser.ignored or parser.title != source.title or not parser.rows:
        raise IngestionError("Incomplete or mismatched regulatory section")
    return parser.rows


def manual(source, data):
    """Historical PDF pp. 16–20. Stop before the first heading of section 2.07."""
    try:
        pdf = PdfReader(BytesIO(data))
        if pdf.is_encrypted or len(pdf.pages) < 20:
            raise ValueError
        pages = [pdf.pages[i].extract_text() for i in range(15, 20)]
    except Exception:
        raise IngestionError("Unreadable or incomplete VA manual") from None
    rows = []
    headings = {"2.05": "Case Assignment and Reassignment", "2.06": "Caseload Redistribution",
                "2.07": "Accessing VALERI"}
    section = None
    for number, page in enumerate(pages, 16):
        lines = [_clean(line) for line in page.splitlines() if line.strip()]
        if source.title not in _clean(page) or "June 9, 2017" not in _clean(page) or f"2-{number - 7}" not in lines:
            raise IngestionError("Check VA edition, page numbering or scanned text")
        for line in lines:
            if any(label in line for label in (source.title, "June 9, 2017", "Chapter 2: Introduction to VALERI")):
                continue
            if line == f"2-{number - 7}":
                continue
            if re.match(r"^2\.0[567]\b", line):
                code = line[:4]
                if (line.casefold() != f"{code} {headings[code]}".casefold()
                        or code != {None: "2.05", "2.05": "2.06", "2.06": "2.07"}.get(section)):
                    raise IngestionError("Unexpected VA section boundary")
                if code == "2.07":
                    if number != 20 or [(r["page"], r["anchor"]) for r in rows] != [
                        (16, "2.05"), (17, "2.05"), (17, "2.06"), (18, "2.06"), (19, "2.06"), (20, "2.06")
                    ]:
                        raise IngestionError("Incomplete VA section range")
                    return rows
                section = code
            elif section:
                if not rows or (rows[-1]["page"], rows[-1]["anchor"]) != (number, section):
                    rows.append({"anchor": section, "heading": headings[section], "authority": "historical_manual",
                                 "page": number, "url": f"{source.edition_url}#page={number}", "text": line})
                else:
                    rows[-1]["text"] += "\n" + line
    raise IngestionError("Missing end of VA section range")


def extract(source, root):
    path = root / source.filename
    try:
        if path.resolve(strict=True) != path.absolute() or not path.is_file():
            raise IngestionError("Expected a local, regular source file")
        data = path.read_bytes()
    except (OSError, RuntimeError):
        raise IngestionError("Source file unavailable") from None
    file_hash = hashlib.sha256(data).hexdigest()
    if source.filename.endswith(".pdf"):
        if file_hash != source.pdf_sha256:
            raise IngestionError("Unreviewed PDF checksum")
        rows = manual(source, data)
    else:
        rows = regulation(source, data)
    # Ignore changing site navigation and telemetry. Pin all extracted text and citation metadata.
    content = json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()
    return {**asdict(source), "file_sha256": file_hash,
            "content_sha256": hashlib.sha256(content).hexdigest(), "passages": rows}


def reviewed_snapshot(home=HOME):
    """Re-extract the registered files and check the approved content before use."""
    result = {"status": "review_only", "sources": {}, "pending": []}
    for ref in CATALOG:
        if ref.classification != "financial-reference" or ref.permitted_uses != ("local_review",):
            raise IngestionError("Invalid financial source scope")
        if not ref.reviewed_sha256:
            result["pending"].append(ref.identifier)
            continue
        try:
            item = extract(ref, home / "sources")
            if item["content_sha256"] != ref.reviewed_sha256:
                raise IngestionError("Content changed. Review the edition and extracted passages")
        except IngestionError as exc:
            raise IngestionError(f"{ref.identifier} - {exc}") from exc
        result["sources"][ref.identifier] = item
    if not result["sources"] or result["pending"]:
        raise IngestionError("Incomplete financial source review")
    return result


def review(home=HOME, *, save=False):
    try:
        result = reviewed_snapshot(home)
    except IngestionError:
        if save:
            publish_snapshot(home / "review.json", {"status": "unavailable"})
        raise
    if save:
        publish_snapshot(home / "review.json", result)
    summary = {key: len(item["passages"]) for key, item in result["sources"].items()}
    return {"mode": "save" if save else "preview", "passages": summary, "pending": result["pending"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--save", action="store_true", help="Write the isolated local review snapshot")
    args = parser.parse_args()
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        print(json.dumps(review(save=args.save), indent=2))
        return 0
    except IngestionError as exc:
        print(f"Review blocked. {exc}", file=sys.stderr)
    except OSError:
        print("Review snapshot unavailable. Check local storage.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
