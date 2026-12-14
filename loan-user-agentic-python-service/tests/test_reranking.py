"""Synthetic evaluation regressions. No model downloads or provider access."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from evaluation import compare_reranking as bench
from evaluation.minilm import rerank
from evaluation.rule_ranking import prioritize
from src.rag.manifest import RelatedSection
from src.rag import search


def hit(number):
    return {
        "chunk_id": str(number), "rank": number, "document_id": "DEMO", "version": "1.0",
        "title": "Guide", "heading": "Handoffs", "text": f"Condition {number}.",
        "page": 1, "section": "1", "department": "Operations", "status": "active",
        "effective_from": "2026-12-01", "effective_until": None, "path": "guide.pdf",
    }


def manual(**overrides):
    sections = {str(i): f"Section {i}" for i in range(1, 11)}
    sections["4"] = "Worked example"
    return SimpleNamespace(**({"sections": sections, "format": "pdf", "related": []} | overrides))


class RerankingTests(unittest.TestCase):
    def test_stable_permutation_reassigns_ranks_without_mutating_fusion(self):
        pool = [hit(1), hit(2), hit(3)]
        ranked = rerank("q", pool, Mock(return_value=[-1, 2, 2]))
        self.assertEqual([(h["chunk_id"], h["rank"]) for h in ranked], [("2", 1), ("3", 2), ("1", 3)])
        self.assertEqual(pool[0]["rank"], 1)

    def test_rejects_nonfinite_or_incomplete_scores(self):
        for values in ([], [1, 2], [float("nan")], [float("inf")]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                rerank("q", [hit(1)], Mock(return_value=values))

    def test_wider_pool_can_recover_missing_evidence_without_leaking_labels(self):
        dense = [hit(i) for i in range(1, 25)]
        ref = dict(hit(24), anchor="Condition 24.")

        def scorer(question, candidates):
            self.assertEqual(question, "Which conditions apply?")
            self.assertTrue(all("anchor" not in h for h in candidates))
            return [int(h["chunk_id"]) for h in candidates]

        result = bench.evaluate("Which conditions apply?", dense, [], [ref], scorer,
                                {("DEMO", "1.0"): manual()}, set())
        self.assertEqual(result["dense_ranks"], [24])
        self.assertEqual(result["bm25_ranks"], [None])
        self.assertEqual(result["depths"][20]["pool_ranks"], [None])
        wide = result["depths"][40]
        self.assertEqual(wide["pool_ranks"], [24])
        self.assertEqual(wide["minilm_ranks"], [1])
        self.assertEqual(wide["rrf"]["found"], 0)
        self.assertEqual(wide["minilm"]["ranks"], [1])
        self.assertEqual(len(wide["minilm"]["chunk_ids"]), 5)

    def test_macro_recall_and_coverage_weight_questions_equally(self):
        refs = [dict(hit(i), anchor=f"Condition {i}.") for i in (1, 2, 3)]
        rows = {key: bench.evaluate("q", [hit(1)], [], labels, Mock(return_value=[0.0]),
                                    {("DEMO", "1.0"): manual()}, set())
                for key, labels in (("a", refs[:1]), ("b", refs))}
        report = bench.summarize(rows, 20)
        self.assertEqual((report["in_pool"], report["required"]), (2, 4))
        self.assertAlmostEqual(report["mean_coverage"], 2 / 3)
        self.assertAlmostEqual(report["minilm"]["mean_recall_at_5"], 2 / 3)


class RuleRankingTests(unittest.TestCase):
    def setUp(self):
        self.link = RelatedSection(document_id="OTHER-001", section="2")
        self.sources = {("DEMO", "1.0"): manual(related=[self.link]), ("OTHER-001", "1.0"): manual()}

    def test_prefers_rules_keeps_example_and_procedure_and_preserves_permutation(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("94761923", 1)]
        result = prioritize(ranked, self.sources, set())
        self.assertEqual([r["section"] for r in result[:5]], list("12346"))
        self.assertCountEqual([r["chunk_id"] for r in result], [h["chunk_id"] for h in ranked])
        self.assertEqual([r["rank"] for r in result], list(range(1, 9)))
        self.assertEqual(ranked[0]["section"], "9")

    def test_no_high_ranking_rule_keeps_minilm_order(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("978461", 1)]
        self.assertEqual(prioritize(ranked, self.sources, set()), ranked)
        self.assertEqual(prioritize([], self.sources, set()), [])

    def test_link_needs_inline_id_manifest_target_and_candidate_in_scope(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("1237472", 1)]
        ranked[3]["document_id"] = ranked[-1]["document_id"] = "OTHER-001"
        ranked[0]["text"] = "See OTHER-001."
        self.assertEqual(prioritize(ranked, self.sources, set())[3]["chunk_id"], "7")
        self.assertEqual(len(prioritize(ranked[:-1], self.sources, set())), 6)
        ranked[0]["text"] = "See OTHER-0010."
        self.assertNotIn("7", [r["chunk_id"] for r in prioritize(ranked, self.sources, set())[:5]])
        ranked[0]["text"] = "See OTHER-001."
        self.sources[("DEMO", "1.0")].related.clear()
        self.assertNotIn("7", [r["chunk_id"] for r in prioritize(ranked, self.sources, set())[:5]])

    def test_split_example_retains_its_continuation(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("127673", 1)]
        self.assertEqual([h["chunk_id"] for h in prioritize(ranked, self.sources, set())[:5]],
                         ["1", "2", "6", "3", "5"])

    def test_rule_opening_must_be_in_pool_and_match_the_selected_source(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("1234711", 1)]
        ranked[5]["document_id"] = "OTHER-001"
        result = prioritize(ranked, self.sources, {"6", "7"})
        self.assertEqual(result[0]["chunk_id"], "7")
        self.assertEqual(prioritize(ranked[:-1], self.sources, {"6", "7"})[0]["chunk_id"], "1")

    def test_related_example_precedes_an_unrelated_example(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("478123", 1)]
        ranked[0]["document_id"] = "OTHER-001"
        result = prioritize(ranked, self.sources, set())
        self.assertEqual(result[3]["chunk_id"], "2")

    def test_second_manual_example_survives_competing_procedure(self):
        ranked = [dict(hit(n), section=s) for n, s in enumerate("4717623", 1)]
        ranked[3]["document_id"] = "OTHER-001"
        result = prioritize(ranked, self.sources, set())
        self.assertEqual([h["chunk_id"] for h in result[3:5]], ["1", "4"])

    def test_faq_cannot_outrank_an_operating_rule_on_dense_evidence(self):
        self.sources[("OTHER-001", "1.0")].sections["1"] = "What can I do?"
        ranked = [dict(hit(n), section=s) for n, s in enumerate("174681", 1)]
        ranked[0]["document_id"] = "OTHER-001"
        ranked[-1]["dense_rank"] = 2
        self.assertEqual(prioritize(ranked, self.sources, set())[0]["chunk_id"], "6")

    def test_validation_uses_separate_cache_with_same_dates_and_no_live_default(self):
        wording = json.loads((bench.ROOT / "paraphrases.json").read_bytes())
        questions = {q["id"]: q for q in json.loads((bench.ROOT / "questions.json").read_bytes())}
        with patch.object(bench, "MiniLM"), patch.object(bench.search, "prepare_scope") as scope, \
                patch.object(bench, "dense_order", side_effect=FileNotFoundError) as dense:
            with self.assertRaises(FileNotFoundError):
                bench.compare(paraphrases=True)
        key = bench.CASES[0]
        scope.assert_called_once_with(wording[key], questions[key]["as_of"])
        self.assertEqual(dense.call_args.args[2], bench.CACHE / "paraphrases" / f"{key}.json")
        self.assertFalse(dense.call_args.kwargs["live"])


class CacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "01.json"
        self.case = {"question": "Synthetic question?", "as_of": "2026-12-13"}
        self.scope = search.SearchScope("2026-12-13", "test", 2, {"a": Mock(), "b": Mock()},
                                        {"1": hit(1), "2": hit(2)})

    @patch.object(search, "dense_rankings")
    def test_missing_cache_is_offline_by_default(self, dense):
        with self.assertRaises(FileNotFoundError):
            bench.dense_order(self.case, self.scope, self.path, live=False)
        dense.assert_not_called()

    @patch.object(search, "dense_rankings")
    def test_resume_reuses_verified_ids_and_does_not_save_text(self, dense):
        dense.return_value = ({"dense": [hit(2), hit(1)]}, 8)
        for fresh in (True, False):
            hits, requested, tokens = bench.dense_order(self.case, self.scope, self.path, live=True)
            self.assertEqual((requested, tokens), (fresh, 8))
            self.assertEqual([h["chunk_id"] for h in hits], ["2", "1"])
        dense.assert_called_once_with(self.case["question"], self.scope, {"dense": self.scope.points}, 2)
        self.assertEqual(set(json.loads(self.path.read_bytes())), {"ids", "tokens", "fingerprint"})

    @patch.object(search, "dense_rankings")
    def test_stale_duplicate_or_out_of_scope_ids_fail_without_retry(self, dense):
        dense.return_value = ({"dense": [hit(1), hit(2)]}, 8)
        bench.dense_order(self.case, self.scope, self.path, live=True)
        data = json.loads(self.path.read_bytes())
        with self.assertRaises(ValueError):
            bench.dense_order(dict(self.case, as_of="2026-11-30"), self.scope, self.path, live=True)
        for ids in (["1"], ["1", "1"], ["1", "hidden"]):
            self.path.write_text(json.dumps(dict(data, ids=ids)), encoding="utf-8")
            with self.assertRaises(ValueError):
                bench.dense_order(self.case, self.scope, self.path, live=True)
        dense.assert_called_once()
