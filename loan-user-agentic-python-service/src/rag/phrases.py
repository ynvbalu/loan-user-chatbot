"""Recognize a copied heading or passage without sending arbitrary chat to search."""

import re
from dataclasses import dataclass

from . import citations, search
from .ingestion import ingest
from .strategy import SearchStrategy


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _heading_key(words: str) -> str:
    # Allow split compounds and a past participle in a heading. Never stem body
    # text, remove negation, or use this comparison to establish a policy fact.
    return re.sub(r"(?<=\w{4})ed\b", "", words).replace(" ", "")


@dataclass(frozen=True, repr=False)
class Phrase:
    document_id: str
    version: str
    section: str
    heading: str
    title: str
    body: str

    @classmethod
    def from_section(cls, document: dict, section: dict) -> "Phrase":
        return cls(document["document_id"], document["version"], section["section"], section["heading"],
                   document["title"], " " + _words(section["text"]) + " ")

    def matches(self, words: str) -> bool:
        return (_heading_key(words) == _heading_key(_words(self.heading))
                or f" {words} " in self.body)


def catalog() -> tuple[Phrase, ...]:
    """Startup routing hints only. Retrieval revalidates the corpus for each request."""
    return tuple(
        Phrase.from_section(doc, section)
        for doc in ingest()["active"].values() if doc["classification"] == "public-training"
        for section in doc["sections"]
    )


def _fragment(text: str) -> str:
    words = _words(text)
    return words if 12 <= len(words) <= 400 and len(words.split()) >= 3 else ""


def find(text: str, entries: tuple[Phrase, ...]) -> Phrase | None:
    words = _fragment(text)
    if not words:
        return None
    matches = [entry for entry in entries if entry.matches(words)]
    return matches[0] if len(matches) == 1 else None


def lookup(text: str, *, strategy: SearchStrategy = SearchStrategy.SEMANTIC) -> dict:
    """Recheck the exact match before ranking within that authorized section."""
    from src.core.backend_client import remaining

    missing = citations.abstain("weak_or_missing_evidence")
    words = _fragment(text)
    if not words:
        return missing
    scope = search.prepare_scope(text, None)
    matches = {}
    for key, chunk in scope.chunks.items():
        entry = Phrase.from_section(chunk, chunk)
        if entry.matches(words):
            matches[key] = entry
    sections = {(m.document_id, m.version, m.section) for m in matches.values()}
    if len(sections) != 1:
        return missing
    entry = next(iter(matches.values()))
    allowed = {k: p for k, p in scope.points.items() if p.payload["chunk_id"] in matches}
    if not allowed:
        return missing
    query = f"{entry.title}\n{entry.heading}\n{text}"
    remaining()
    rankings, _ = search.rank_groups(query, scope, {"phrase": allowed}, strategy)
    for rank, result in enumerate(rankings["phrase"], 1):
        if result["chunk_id"] not in matches:
            continue
        if strategy == SearchStrategy.SEMANTIC and result["score"] < search.MIN_SCORE:
            continue
        hit = scope.chunks[result["chunk_id"]]
        quote = hit["text"].strip()
        if _heading_key(words) == _heading_key(_words(hit["heading"])):
            # Overlapping continuation chunks repeat the heading but start mid-sentence.
            if hit["start"] != 0:
                continue
        else:
            # A row label by itself can be a complete lookup. Retain its treatment
            # and evidence columns. A wrapped passage keeps the complete chunk.
            quote = next((line.strip() for line in quote.splitlines()
                          if (" " + _words(line) + " ").startswith(" " + words + " ")), quote)
        if 12 <= len(quote) <= 900:
            return {"as_of": scope.when, **citations.passage_quote(hit, f"E{rank}", quote)}
    return missing
