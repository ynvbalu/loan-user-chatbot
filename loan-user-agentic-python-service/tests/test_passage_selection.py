"""Check passage selection and paired evidence scoring with no external calls."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from evaluation import compare_reranking as bench
from evaluation.passage_selection import select_passages


def passage(rank, section="1", **changes):
    return {
        "chunk_id": str(rank), "document_id": "TRAIN", "version": "1.0",
        "rank": rank, "section": section, "heading": "Conditions",
        "text": "Initial rule", "dense_rank": None, "bm25_rank": None,
    } | changes


class PassageTests(unittest.TestCase):
    def setUp(self):
        headings = {str(i): f"Section {i}" for i in range(1, 11)}
        headings["4"] = "Worked example"
        guide = SimpleNamespace(sections=headings, format="pdf")
        self.sources = {("TRAIN", "1.0"): guide, ("OTHER", "1.0"): guide}

    def choose(self, question, candidates, baseline=None, openings=()):
        result = select_passages(question, candidates, candidates if baseline is None else baseline,
                                 self.sources, set(openings))
        self.assertCountEqual([h["chunk_id"] for h in candidates], [h["chunk_id"] for h in result])
        self.assertEqual([h["rank"] for h in result], list(range(1, len(candidates) + 1)))
        return [h["chunk_id"] for h in result[:5]]

    def test_recovery_prioritizes_missing_reply_but_confirmation_alone_does_not(self):
        hits = [passage(i) for i in range(1, 6)] + [
            passage(6, "8", heading="Missing reply incident"),
            passage(7, "2", heading="Recovery limits"),
            passage(8, "9", heading="Recovery references"),
        ]
        for question in ("I lost my response", "I never received an answer", "Can I retry?"):
            self.assertEqual(self.choose(question, hits), ["6", "7", "1", "2", "3"])
        self.assertEqual(self.choose("How do I confirm a proposal?", hits), list("12345"))
        self.assertEqual(hits[5]["rank"], 6)

    def test_numbers_match_whole_values_and_keep_table_alongside_example(self):
        hits = [passage(i) for i in range(1, 4)] + [
            passage(4, "4", text="180 assignments"), passage(5, "6", text="118 assigned"),
            passage(6, "7", text="18 files"), passage(7, "6", text="At 18, pause"),
        ]
        self.assertEqual(self.choose("I have 18 assignments", hits), list("12367"))
        self.assertEqual(self.choose("What about OPS-18?", hits), list("12345"))

    def test_split_example_opening_must_already_be_highly_ranked(self):
        hits = [passage(i) for i in range(1, 5)] + [passage(5, "7"), passage(6, "7")]
        self.assertEqual(self.choose("Example?", hits, openings=["6"]), list("12345"))
        ranked = [*hits[:3], dict(hits[5], rank=4), hits[4], dict(hits[3], rank=6)]
        self.assertEqual(self.choose("Example?", ranked, hits, ["6"]), list("12346"))

    def test_top_keyword_rule_stays_in_represented_edition(self):
        hits = [passage(i) for i in range(1, 5)] + [passage(5, "7"), passage(6, "3", bm25_rank=1)]
        self.assertEqual(self.choose("Requirements?", hits), list("12346"))
        hits[-1]["document_id"] = "OTHER"
        self.assertEqual(self.choose("Requirements?", hits), list("12345"))

    def test_consensus_requires_all_three_signals(self):
        hits = [passage(i) for i in range(1, 5)] + [
            passage(5, "7"), passage(6, "2", dense_rank=3, bm25_rank=5),
        ]
        self.assertEqual(self.choose("Compare", hits), list("12346"))
        hits[-1]["dense_rank"] = None
        self.assertEqual(self.choose("Compare", hits), list("12345"))

    def test_empty_scope_and_rejected_mismatched_or_duplicate_candidates(self):
        self.assertEqual(self.choose("Retry", []), [])
        for baseline in ([passage(1), passage(1)], [passage(1), passage(3)], [passage(2)]):
            with self.assertRaises(ValueError):
                self.choose("Retry", [passage(1), passage(2)], baseline)

    def test_comparison_counts_a_loss_and_gain_even_when_recall_is_unchanged(self):
        hits = [passage(i, str(i), text=f"Item {i}") for i in range(1, 7)]
        refs = [dict(h, anchor=h["text"]) for h in hits[-2:]]
        with patch.object(bench, "rank_documents", return_value=([], [], hits)) as run, \
                patch.object(bench, "prioritize", return_value=hits), \
                patch.object(bench, "select_passages", return_value=hits[:4] + [hits[5], hits[4]]), \
                patch.object(bench, "refine", return_value=hits[:5]):
            row = bench.measure_documents("Synthetic", [], [], [], {}, None, refs)
        run.assert_called_once()
        self.assertEqual(row["found"], row["passages"]["found"])
        self.assertEqual((row["passages"]["added"], row["passages"]["lost"]), (1, 1))
        self.assertEqual((row["refined"]["added"], row["refined"]["lost"]), (1, 1))

    def test_new_wording_is_distinct_and_offline_by_default(self):
        questions = json.loads((bench.ROOT / "passage_validation.json").read_bytes())
        with patch.object(bench, "MiniLM"), patch.object(bench.search, "prepare_scope") as scope, \
                patch.object(bench, "dense_order", side_effect=FileNotFoundError) as dense:
            with self.assertRaises(FileNotFoundError):
                bench.compare(documents=True, passage_validation=True)
        first = bench.CASES[0]
        self.assertEqual(scope.call_args.args[0], questions[first])
        self.assertEqual(dense.call_args.args[2], bench.CACHE / "passage_validation" / f"{first}.json")
        self.assertFalse(dense.call_args.kwargs["live"])
        with self.assertRaises(ValueError):
            bench.compare(validation=True, passage_validation=True)
