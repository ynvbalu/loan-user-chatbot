"""Offline regressions for versioned manual selection and the separate validation set."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from evaluation import compare_reranking as bench
from evaluation.document_retrieval import edition, profiles, rank_documents, shortlist
from evaluation.rule_ranking import prioritize


def manual(faq=False):
    headings = {str(i): f"Section {i}" for i in range(1, 11)}
    if faq:
        headings["1"] = "What happens next?"
    return SimpleNamespace(sections=headings, format="md" if faq else "pdf",
                           related=[], title="Manual", department="Training")


def passage(rank, doc, section="1", text="Conditions", version="1.0"):
    return {
        "chunk_id": str(rank), "rank": rank, "document_id": doc, "version": version,
        "title": "Manual", "heading": "Handoffs", "text": text, "start": 0, "section": section,
        "page": 1, "department": "Training", "status": "active", "effective_from": "2026-12-01",
        "effective_until": None, "path": "training.pdf",
    }


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.sources = {(name, "1.0"): manual(name == "FAQ-01")
                        for name in ("FAQ-01", "A-02", "B-03", "C-04", "D-05")}

    def test_profiles_exclude_navigation_and_duplicate_continuations(self):
        opening = passage(1, "A-02", text="Opening rule")
        tail = dict(passage(2, "A-02", text="Continuation"), start=50)
        history = passage(3, "A-02", "10", "Old rule")
        cards = profiles([tail, history, opening], self.sources)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["text"], "Handoffs Opening rule")

    def test_one_vote_per_edition_and_listing_limit(self):
        hits = [passage(i, name) for i, name in enumerate(
            ["A-02", "B-03", "B-03", "B-03", "C-04", "D-05"], 1)]
        chosen, targets = shortlist(hits, [], [], self.sources)
        self.assertEqual(chosen, [("A-02", "1.0"), ("B-03", "1.0"), ("C-04", "1.0")])
        self.assertEqual(targets, [])

    def test_faq_requires_two_retrievers_and_only_resolves_eligible_exact_ids(self):
        faq = passage(1, "FAQ-01", text="See B-030, UNKNOWN-9 and D-05. Then D-05 again.")
        dense = [faq, passage(2, "A-02"), passage(3, "B-03"), passage(4, "D-05")]
        chosen, targets = shortlist(dense, [faq], [], self.sources)
        self.assertEqual(targets, [("D-05", "1.0")])
        self.assertEqual(chosen[1], targets[0])
        self.assertEqual(shortlist(dense, [], [], self.sources)[1], [])
        self.assertEqual(shortlist(dense[:-1], [faq], [], self.sources)[1], [])

    def test_ambiguous_revisions_do_not_resolve_to_a_directory_target(self):
        faq = passage(1, "FAQ-01", text="See A-02.")
        dense = [faq, passage(2, "A-02"), passage(3, "A-02", version="2.0")]
        self.assertEqual(shortlist(dense, [faq], [], self.sources)[1], [])

    def test_directory_can_supply_a_missing_rule_but_cannot_override_a_strong_rule(self):
        hits = [passage(i, "FAQ-01") for i in range(1, 6)] + [passage(6, "B-03")]
        ranked = prioritize(hits, self.sources, set(), directory=("B-03", "1.0"))
        self.assertEqual(ranked[0]["document_id"], "B-03")
        hits[0] = passage(1, "A-02")
        ranked = prioritize(hits, self.sources, set(), directory=("B-03", "1.0"))
        self.assertEqual(ranked[0]["document_id"], "A-02")

    def test_reranker_only_sees_shortlisted_passages_in_second_pass(self):
        hits = [passage(i, name) for i, name in enumerate(["A-02", "B-03", "C-04", "D-05"], 1)]
        scorer = Mock(side_effect=[[4, 3, 2, 1], [3, 2, 1]])
        chosen, _, ranked = rank_documents("Handoff?", hits, hits, [], self.sources, scorer)
        self.assertEqual(scorer.call_count, 2)
        self.assertEqual([edition(h) for h in scorer.call_args.args[1]], chosen)
        self.assertEqual({edition(h) for h in ranked}, set(chosen))
        self.assertEqual([h["rank"] for h in ranked], [1, 2, 3])

    def test_unverified_lexical_hit_or_missing_dense_result_stops_before_scoring(self):
        scorer = Mock()
        chunks = [passage(1, "A-02"), passage(2, "B-03")]
        for dense, lexical in ((chunks, [passage(3, "A-02")]), (chunks[:1], [])):
            with self.assertRaises(ValueError):
                rank_documents("Handoff?", chunks, dense, lexical, self.sources, scorer)
        self.assertEqual(rank_documents("Handoff?", [], [], [], self.sources, scorer), ([], [], []))
        scorer.assert_not_called()

    def test_validation_is_offline_by_default_and_uses_a_dedicated_cache(self):
        wording = json.loads((bench.ROOT / "document_validation.json").read_bytes())
        self.assertEqual(len(set(wording.values())), len(bench.CASES))
        with patch.object(bench, "MiniLM"), patch.object(bench.search, "prepare_scope") as scope, \
                patch.object(bench, "dense_order", side_effect=FileNotFoundError) as dense:
            with self.assertRaises(FileNotFoundError):
                bench.compare(documents=True, validation=True)
        key = bench.CASES[0]
        self.assertEqual(scope.call_args.args[0], wording[key])
        self.assertEqual(dense.call_args.args[2], bench.CACHE / "document_validation" / f"{key}.json")
        self.assertFalse(dense.call_args.kwargs["live"])
        with self.assertRaises(ValueError):
            bench.compare(validation=True, paraphrases=True)

    def test_manual_coverage_and_evidence_recall_have_separate_denominators(self):
        rows = {"one": {"found": 1, "required": 2, "manuals_found": 1, "required_manuals": 1,
                        "candidates": 2, "ranking_ms": 3, "recall_at_5": .5},
                "two": {"found": 1, "required": 1, "manuals_found": 1, "required_manuals": 1,
                        "candidates": 4, "ranking_ms": 6, "recall_at_5": 1}}
        for row in rows.values():
            row["passages"] = dict(row, added=0, lost=0, selection_ms=0.4)
            row["refined"] = row["passages"].copy()
        report = bench.document_summary(rows)
        self.assertEqual(report["passages"]["mean_recall_at_5"], .75)
        self.assertEqual(report["refined"]["mean_recall_at_5"], .75)
        self.assertEqual(report["manuals_found"], 2)
        self.assertEqual(report["mean_recall_at_5"], .75)
        self.assertEqual(report["median_candidates"], 3)
