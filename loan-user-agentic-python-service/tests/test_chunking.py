"""Offline regression tests. The test tokenizer needs no external vocabulary file."""

import json
import unittest
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import tiktoken

from evaluation.compare_chunks import ANSWERS, compare
from src.rag.chunking import (
    STRATEGIES,
    Budget,
    ChunkingError,
    build_chunks,
    refresh_chunks,
    split_section,
)
from src.rag.ingestion import IngestionError, ingest

# One token per UTF-8 byte makes Unicode boundaries and exact budgets reproducible
# on a new machine, even without the CLI's reference vocabulary in the local cache.
ENCODER = tiktoken.Encoding(
    name="offline-test-bytes",
    pat_str=r"(?s).+",
    mergeable_ranks={bytes([i]): i for i in range(256)},
    special_tokens={},
)


def split(text, size, overlap=0, strategy="fixed", prefix=""):
    return list(split_section(text, prefix, strategy, Budget(size, overlap), ENCODER))


class WindowTest(unittest.TestCase):
    def test_prefix_reserve_and_exact_overlap(self):
        chunks = split("abcdefghijklmn", 12, 2, prefix="ID")
        self.assertEqual([c["text"] for c in chunks], ["abcdefgh", "ghijklmn"])
        self.assertEqual([c["token_count"] for c in chunks], [10, 10])
        self.assertEqual([c["overlap_tokens"] for c in chunks], [0, 2])

    def test_paragraph_and_row_boundaries(self):
        text = "First rule.\n\nSecond rule applies to a different loan."
        self.assertEqual(split(text, 24, strategy="section_aware")[0]["text"], "First rule.\n\n")
        row = "| 409 | Key conflict. Check original. |\n"
        table = "| 404 | Loan missing. Stop. |\n" + row + "| 200 | Verify. |\n"
        fixed = split(table, 54, 5)
        aware = split(table, 54, 5, strategy="section_aware")
        self.assertFalse(any(row in c["text"] for c in fixed))
        self.assertTrue(any(row in c["text"] for c in aware))
        self.assertEqual(aware[0]["boundary"], "row")

    def test_unicode_slices_and_oversized_word(self):
        text = "é中😀" * 12
        for strategy in STRATEGIES:
            chunks = split(text, 12, 4, strategy)
            self.assertEqual(chunks[0]["start"], 0)
            self.assertEqual(chunks[-1]["end"], len(text))
            self.assertEqual(chunks[0]["boundary"], "token")
            for part in chunks:
                self.assertEqual(part["text"], text[part["start"]:part["end"]])
                self.assertLessEqual(part["token_count"] + 2, 12)
                self.assertLessEqual(part["overlap_tokens"], 4)

    def test_large_overlap_cannot_stall_on_multibyte_character(self):
        for strategy in STRATEGIES:
            chunks = split("abc😀z", 6, 3, strategy)
            self.assertEqual([c["text"] for c in chunks], ["abc", "😀", "z"])

    def test_reject_invalid_budgets_and_unrepresentable_input(self):
        for size, overlap in ((-1, 0), (8, -1), (8, 6), (2, 0)):
            with self.subTest(size=size, overlap=overlap), self.assertRaises(ChunkingError):
                Budget(size, overlap)
        with self.assertRaises(ChunkingError):
            split("text", 10, 1, prefix="heading")
        with self.assertRaises(ChunkingError):
            split("😀", 4)
        with self.assertRaises(ChunkingError):
            split("  ", 20)
        with self.assertRaises(ChunkingError):
            split("rule", 20, strategy="unknown")


class LibraryChunkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = ingest()
        cls.budget = Budget(480, 72)
        cls.result = build_chunks(cls.snapshot, cls.budget, ENCODER)

    def test_lossless_reconstruction_and_exact_accounting(self):
        for name, groups in self.result["strategies"].items():
            for status, chunks in groups.items():
                grouped = defaultdict(list)
                for chunk in chunks:
                    key = f'{chunk["document_id"]}@{chunk["version"]}'
                    doc = self.snapshot[status][key]
                    self.assertEqual(chunk["status"], status)
                    self.assertEqual(chunk["strategy"], name)
                    for field in ("path", "sha256", "classification", "effective_from", "effective_until"):
                        self.assertEqual(chunk[field], doc.get(field))
                    grouped[key, chunk["section"]].append(chunk)
                for key, doc in self.snapshot[status].items():
                    for section in doc["sections"]:
                        text = section["text"]
                        end = 0
                        for part in grouped[key, section["section"]]:
                            self.assertEqual(part["page"], section["page"])
                            self.assertEqual(part["heading"], section["heading"])
                            self.assertIn(section["heading"], part["prefix"])
                            self.assertLessEqual(part["start"], end)
                            self.assertGreater(part["end"], end)
                            self.assertEqual(part["text"], text[part["start"]:part["end"]])
                            actual_overlap = len(text[part["start"]:end].encode())
                            self.assertEqual(actual_overlap, part["overlap_tokens"])
                            self.assertLessEqual(actual_overlap, self.budget.overlap)
                            count = len((part["prefix"] + part["text"]).encode())
                            self.assertEqual(count, part["token_count"])
                            self.assertLessEqual(count + self.budget.reserved, self.budget.max_tokens)
                            end = part["end"]
                        self.assertEqual(end, len(text))

    def test_deterministic_output_and_distinct_ids(self):
        self.assertEqual(self.result, build_chunks(self.snapshot, self.budget, ENCODER))
        ids = [row["chunk_id"] for groups in self.result["strategies"].values()
               for chunks in groups.values() for row in chunks]
        self.assertEqual(len(set(ids)), len(ids))

    def test_evidence_survives_at_original_location(self):
        report = compare(self.snapshot, self.result, json.loads(ANSWERS.read_bytes()))
        for name in STRATEGIES:
            self.assertEqual(report[name]["references"], 67)
            self.assertEqual(report[name]["intact_references"], 67)
            self.assertEqual(report[name]["markdown_rows"], 62)

    def test_comparison_rejects_stale_chunks(self):
        stale = dict(self.result, as_of="2026-10-01")
        with self.assertRaises(ValueError):
            compare(self.snapshot, stale, {})
        changed = json.loads(json.dumps(self.result))
        changed["strategies"]["fixed"]["active"][0]["text"] = "unverified"
        with self.assertRaises(ValueError):
            compare(self.snapshot, changed, {})

    def test_failed_refresh_invalidates_previous_chunks(self):
        with self.assertRaises(ChunkingError):
            build_chunks({"status": "unavailable"}, self.budget, ENCODER)
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "chunks.json"
            refresh_chunks(self.budget, ENCODER, output=output)
            self.assertEqual(json.loads(output.read_bytes()), self.result)
            with self.assertRaises(IngestionError):
                refresh_chunks(self.budget, ENCODER, root=Path(tmp), output=output)
            self.assertEqual(json.loads(output.read_bytes()), {"status": "unavailable"})
            with self.assertRaises(ChunkingError):
                refresh_chunks(Budget(12, 0), ENCODER, output=output)
            self.assertEqual(json.loads(output.read_bytes()), {"status": "unavailable"})


if __name__ == "__main__":
    unittest.main()
