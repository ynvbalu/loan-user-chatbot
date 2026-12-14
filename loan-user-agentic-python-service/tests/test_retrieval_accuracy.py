"""Offline checks of the optional final evidence selection pass."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from evaluation import compare_reranking as bench
from evaluation.retrieval_accuracy import refine
from src.rag.manifest import RelatedSection


def source(*links):
    return SimpleNamespace(
        sections={str(i): f"Section {i}" for i in range(1, 11)}, format="pdf",
        related=[RelatedSection(document_id=name, section=section) for name, section in links],
    )


def hit(rank, document="POL-01", section="1", **changes):
    return {
        "chunk_id": str(rank), "rank": rank, "document_id": document, "version": "1.0",
        "title": "Manual", "heading": "Training", "text": "Rule", "start": 0,
        "section": section, "page": 1, "department": "Training", "status": "active",
        "effective_from": "2026-12-01", "effective_until": None, "path": "guide.pdf",
        "bm25_rank": None, "dense_rank": rank,
    } | changes


class AccuracyTests(unittest.TestCase):
    def setUp(self):
        self.sources = {
            ("POL-01", "1.0"): source(("HOW-02", "2")),
            ("HOW-02", "1.0"): source(("POL-01", "1")),
        }
        self.rows = [hit(i, section=str(i)) for i in range(1, 6)]
        self.rows[0]["text"] = "See HOW-02 for the decision."
        self.target = hit(6, "HOW-02", "2")

    def run_selection(self, extras, question="Is this allowed?"):
        return refine(question, self.rows, self.rows, self.rows + extras, self.sources)

    def test_one_reviewed_reference_recovers_omitted_manual_and_keeps_five(self):
        results = self.run_selection([self.target, hit(7, "HOW-02", "1")])
        self.assertEqual([r["chunk_id"] for r in results], list("12346"))
        self.assertEqual([r["rank"] for r in results], [1, 2, 3, 4, 5])
        self.assertEqual(self.target["rank"], 6)
        self.assertEqual(self.rows[-1]["chunk_id"], "5")

    def test_no_out_of_scope_ambiguous_or_wrong_section_expansion(self):
        self.sources["HOW-02", "2.0"] = source()
        for extras in ([], [dict(self.target, start=50)], [hit(6, "HOW-02", "3")],
                       [self.target, hit(7, "HOW-02", "2", version="2.0")]):
            with self.subTest(count=len(extras)):
                self.assertEqual(self.run_selection(extras), self.rows)

    def test_link_requires_both_exact_mention_and_reviewed_reference(self):
        self.rows[0]["text"] = "See HOW-020."
        self.assertEqual(self.run_selection([self.target]), self.rows)
        self.rows[0]["text"] = "See HOW-02."
        self.sources["POL-01", "1.0"].related.clear()
        self.assertEqual(self.run_selection([self.target]), self.rows)

    def test_recovery_requires_matching_intent_and_reverse_reference(self):
        self.rows[0].update(text="Check existing records.", heading="Recovery limits")
        extra = hit(7, "HOW-02", "3", text="See POL-01.", heading="Recovery")
        extras = [self.target, extra]
        self.assertEqual(self.run_selection(extras), self.rows)
        self.assertEqual(self.run_selection(extras, "I lost my reply")[-1]["chunk_id"], "7")
        self.sources["HOW-02", "1.0"].related.clear()
        self.assertEqual(self.run_selection(extras, "I lost my reply"), self.rows)

    def test_quantity_prefers_initial_load_over_result_in_same_edition(self):
        self.rows[-1].update(section="7", text="Adding 5 produces 27.")
        candidates = self.rows + [
            hit(6, "HOW-02", "7", text="Holds 27 already."),
            hit(7, section="8", text="Holds 270 assignments."),
            hit(8, section="8", text="Holds 27 assignments."),
        ]
        selected = refine("An officer has 27 loans", candidates, self.rows, candidates, self.sources)
        self.assertEqual(selected[-1]["chunk_id"], "8")
        self.rows[-1]["text"] = "The officer has 27 active files."
        selected = refine("An officer has 27 loans", candidates, self.rows, candidates, self.sources)
        self.assertEqual(selected, self.rows)

    def test_disagreement_requires_two_rankings_and_a_strong_rule(self):
        candidates = [hit(i, "HOW-02", "2", dense_rank=i+5) for i in range(1, 6)]
        baseline = [hit(6)] + candidates[:4]
        candidates.append(baseline[0])
        self.assertEqual(refine("Scope?", candidates, baseline, candidates, self.sources)[0]["document_id"],
                         "POL-01")
        candidates[0]["bm25_rank"] = 1
        selected = refine("Scope?", candidates, baseline, candidates, self.sources)
        self.assertEqual(selected[0]["document_id"], "HOW-02")

    def test_rejects_wrong_version_and_supports_empty_scope(self):
        self.assertEqual(refine("Scope?", [], [], [], {}), [])
        with self.assertRaises(ValueError):
            refine("Scope?", self.rows, self.rows, [dict(h, version="2.0") for h in self.rows], self.sources)

    def test_new_set_is_distinct_and_uses_only_its_own_cache_by_default(self):
        words = json.loads((bench.ROOT / "accuracy_validation.json").read_bytes())
        with patch.object(bench, "MiniLM"), patch.object(bench.search, "prepare_scope") as scope, \
                patch.object(bench, "dense_order", side_effect=FileNotFoundError) as dense:
            with self.assertRaises(FileNotFoundError):
                bench.compare(documents=True, accuracy_validation=True)
        key = bench.CASES[0]
        self.assertEqual(scope.call_args.args[0], words[key])
        self.assertEqual(dense.call_args.args[2], bench.CACHE / "accuracy_validation" / f"{key}.json")
        self.assertFalse(dense.call_args.kwargs["live"])
        with self.assertRaises(ValueError):
            bench.compare(accuracy_validation=True, validation=True)
