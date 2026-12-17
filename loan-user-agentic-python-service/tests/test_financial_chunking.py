"""Offline tests for the review-to-chunks handoff and citation boundaries."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import tiktoken

from src.rag import financial_chunking as fc
from src.rag.chunking import Budget, ChunkingError
from src.rag.ingestion import IngestionError, publish_snapshot

ENCODER = tiktoken.Encoding(
    name="financial-test-bytes", pat_str=r"(?s).+",
    mergeable_ranks={bytes([i]): i for i in range(256)}, special_tokens={},
)


def source(identifier, rows, historical=False):
    return {
        "identifier": identifier, "edition": "2017-06-09" if historical else "2023-04-19",
        "historical": historical, "permitted_uses": ("local_review",),
        "classification": "financial-reference", "passages": rows,
    }


def clause(anchor, body, authority="regulation"):
    return {"anchor": anchor, "heading": "Sample rule", "authority": authority,
            "text": body, "url": "https://example.org/#" + anchor, "references": ["https://example.org/scope"]}


def page(number, body, section="2.06"):
    return {"anchor": section, "page": number, "heading": "Absences", "authority": "historical_manual",
            "text": body, "url": "https://example.org/file.pdf#page=" + str(number)}


class FinancialChunksTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.review = self.home / "review.json"
        self.out = self.home / "chunks.json"
        self.data = {"status": "review_only", "pending": [], "sources": {
            "CFPB": source("CFPB", [
                clause("b", "General scope."), clause("b-1", "Conditions."),
                clause("b-1-i", "Only when eligible. " * 50),
                clause("40-a-Interp-1", "Example only.", "official_interpretation"),
            ]),
            "VA": source("VA", [
                page(17, "Assignment.", "2.05"), page(17, "Redistribution."),
                page(18, "Absences\n1. Technicians. 20 days: review. 21 days: may request.\n"
                         "2. Officers. " + "Separate details. " * 28),
                page(19, "Continued on this page."),
            ], historical=True),
        }}
        self.fresh = self.enterContext(patch.object(fc, "reviewed_snapshot", return_value=self.data))
        self.enterContext(patch.object(fc, "offline_encoder", return_value=ENCODER))
        publish_snapshot(self.review, self.data)

    def test_preview_and_save_are_deterministic(self):
        preview = fc.run(self.home)
        self.assertEqual(preview["passages"], 8)
        self.assertGreater(preview["total_chunks"], 8)
        self.assertFalse(self.out.exists())
        fc.run(self.home, save=True)
        initial = self.out.read_bytes()
        fc.run(self.home, save=True)
        self.assertEqual(initial, self.out.read_bytes())
        self.assertEqual(json.loads(initial)["status"], "review_only")

    def test_reconstruct_every_passage_within_token_and_citation_bounds(self):
        result = fc.build(self.home, ENCODER)
        ids = set()
        for key, src in self.data["sources"].items():
            chunks = result["sources"][key]["chunks"]
            for row in src["passages"]:
                end = 0
                for chunk in chunks:
                    if (chunk["anchor"], chunk["url"]) != (row["anchor"], row["url"]):
                        continue
                    start, stop = chunk["start"], chunk["end"]
                    self.assertLessEqual(start, end)
                    self.assertGreater(stop, end)
                    self.assertEqual(chunk["text"], row["text"][start:stop])
                    overlap = len(ENCODER.encode_ordinary(row["text"][start:end]))
                    self.assertEqual(overlap, chunk["overlap_tokens"])
                    self.assertLessEqual(overlap, fc.BUDGET.overlap)
                    end = stop
                    total = len(ENCODER.encode_ordinary(chunk["prefix"] + chunk["text"]))
                    self.assertEqual(total, chunk["token_count"])
                    self.assertLessEqual(total + fc.BUDGET.reserved, fc.BUDGET.max_tokens)
                    self.assertEqual(chunk["historical"], src["historical"])
                    self.assertEqual(chunk["authority"], row["authority"])
                    self.assertEqual(chunk["permitted_uses"], ("local_review",))
                    self.assertNotIn(chunk["chunk_id"], ids)
                    ids.add(chunk["chunk_id"])
                self.assertEqual(end, len(row["text"]))

    def test_distinct_roles_and_interpretations(self):
        sources = fc.build(self.home, ENCODER)["sources"]
        chunks = sources["CFPB"]["chunks"]
        for child in [c for c in chunks if c["anchor"] == "b-1-i"]:
            self.assertEqual(child["parent_anchors"], ["b", "b-1"])
            self.assertEqual(child["references"], ["https://example.org/scope"])
        self.assertEqual(chunks[-1]["parent_anchors"], [])
        self.assertIn("official_interpretation", chunks[-1]["prefix"])
        item = next(c for c in sources["VA"]["chunks"] if c["page"] == 18)
        self.assertIn("20 days: review. 21 days: may request.", item["text"])
        self.assertNotIn("Officers", item["text"])
        self.assertIn("historical_manual", item["prefix"])

    def test_reject_orphaned_clauses_and_impossible_budgets(self):
        with self.assertRaises(ChunkingError):
            fc.build(self.home, ENCODER, Budget(20, 1))
        self.data["sources"]["CFPB"]["passages"].pop(0)
        publish_snapshot(self.review, self.data)
        with self.assertRaisesRegex(ChunkingError, "parent"):
            fc.build(self.home, ENCODER)

    def test_altered_or_missing_review_invalidates_save_only(self):
        fc.run(self.home, save=True)
        saved = self.out.read_bytes()
        for data in (b"{}", b"broken", self.review.read_bytes().replace(b"local_review", b"publish")):
            self.review.write_bytes(data)
            with self.assertRaises(IngestionError):
                fc.run(self.home)
            self.assertEqual(saved, self.out.read_bytes())
        self.review.unlink()
        with self.assertRaises(IngestionError):
            fc.run(self.home, save=True)
        self.assertEqual(json.loads(self.out.read_bytes()), {"status": "unavailable"})

    def test_missing_source_cannot_use_previous_review(self):
        self.fresh.side_effect = IngestionError("Source file unavailable")
        with self.assertRaises(IngestionError):
            fc.run(self.home, save=True)
        self.assertEqual(json.loads(self.out.read_bytes()), {"status": "unavailable"})
