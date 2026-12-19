"""Offline checks for the paired financial comparison."""

import os
import unittest
from unittest.mock import Mock, patch

from evaluation import compare_financial as comparison
from evaluation.financial_cases import CASES

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline", "MISTRAL_API_KEY": "offline"}):
    from src.core import token_usage


class ComparisonTests(unittest.TestCase):
    def test_independent_preview_and_distinct_key(self):
        cases = comparison.INDEPENDENT
        previous = {c.question.casefold() for c in CASES + comparison.HOLDOUT}
        self.assertEqual(len(cases), 15)
        self.assertEqual(len({c.question.casefold() for c in cases} - previous), 15)
        self.assertEqual(sum(bool(c.required) for c in cases), 10)
        with patch.object(comparison, "search_snapshot", return_value=({}, {})), \
                patch.object(comparison.validation, "preflight") as check, \
                patch.object(comparison.minilm, "load_scorer") as scorer, \
                patch.object(comparison.chat, "client") as client:
            report = comparison.run(independent=True)
            self.assertEqual(report["dataset"], "independent")
            self.assertEqual(report["required_locations"], 16)
            check.assert_called_once_with({}, cases)
            client.assert_not_called()
            scorer.assert_not_called()

    def test_selected_dataset_drives_every_comparison(self):
        from src.config import settings

        for independent, cases in ((True, comparison.INDEPENDENT), (False, comparison.HOLDOUT)):
            with self.subTest(independent=independent), \
                    patch.object(settings, "LLM_PROVIDER", comparison.Provider.MISTRAL), \
                    patch.object(comparison, "search_snapshot", return_value=({}, {})), \
                    patch.object(comparison.validation, "preflight"), \
                    patch.object(comparison.minilm, "load_scorer"), \
                    patch.object(comparison.chat, "client", return_value=(Mock(), Mock())), \
                    patch.object(comparison, "compare", side_effect=lambda case, *_: case.id) as compare, \
                    patch.object(comparison, "summarize") as summarize:
                emitted = []
                comparison.run(live=True, independent=independent, emit=emitted.append)
                self.assertEqual(emitted, [case.id for case in cases])
                self.assertEqual([call.args[0] for call in compare.call_args_list], list(cases))
                summarize.assert_called_once_with(emitted)

    def test_holdout_is_distinct_and_preview_skips_providers(self):
        questions = {c.question.casefold() for c in comparison.HOLDOUT}
        self.assertEqual(len(questions), 15)
        self.assertFalse(questions.intersection(c.question.casefold() for c in CASES))
        self.assertEqual(sum(bool(c.required) for c in comparison.HOLDOUT), 10)
        with patch.object(comparison, "search_snapshot", return_value=({}, {})), \
                patch.object(comparison.validation, "preflight") as check, \
                patch.object(comparison.chat, "client") as client:
            report = comparison.run()
            self.assertEqual(report["dataset"], "holdout")
            self.assertEqual(report["required_locations"], 23)
            check.assert_called_once_with({}, comparison.HOLDOUT)
            client.assert_not_called()

    def test_paired_scoring_detects_loss_and_shares_usage(self):
        case = comparison.HOLDOUT[0]
        chunks = {}
        hits = []
        for key in case.required:
            source, edition, authority, anchor = key.split("/")
            citation = dict(chunk_id=key, source_id=source, edition=edition, authority=authority,
                            anchor=anchor, parent_anchors=["a"] if anchor == "a-11" else ["a", "a-11"])
            chunks[key] = citation
            hits.append(dict(citation=citation, text="synthetic"))
        with patch.object(comparison.financial_search, "run",
                          return_value=dict(candidates=hits, prompt_tokens=20)) as search, \
                patch.object(comparison.validation, "classify", return_value=("supported", [0, 1, 2])) as judge, \
                patch.object(token_usage, "track_usage") as tracker:
            tracker.return_value.__enter__.return_value.snapshot.return_value = Mock(
                input_tokens=10, output_tokens=5, estimated_cost_usd=0.001)
            row = comparison.compare(case, chunks, Mock(), Mock(), Mock(return_value=[1, 2, -1, -2]), None)
        search.assert_called_once()
        judge.assert_called_once()
        self.assertTrue(row["raw"])
        self.assertFalse(row["reviewed"])
        self.assertEqual(row["lost_required"], [case.required[2]])
        self.assertEqual(row["raw_selected"], sorted(case.required))
        self.assertEqual(row["reviewed_selected"], sorted(case.required[:2]))
        report = comparison.summarize([row])
        self.assertEqual(report["regressed"], 1)
        self.assertEqual(report["scorer_cases"], 1)
        self.assertAlmostEqual(report["shared_estimated_usd"], 0.001002)
        self.assertIsNone(comparison.summarize([dict(row, chat_usd=None)])["shared_estimated_usd"])

    def test_unsupported_and_invalid_results_are_distinct(self):
        with patch.object(comparison.financial_search, "run", return_value=dict(candidates=[])), \
                patch.object(comparison.validation, "classify",
                             side_effect=[("abstain", []), ("invalid_shape", [])]):
            rows = [comparison.compare(case, {}, Mock(), Mock(), Mock(), None)
                    for case in comparison.HOLDOUT[-2:]]
        report = comparison.summarize(rows)
        self.assertEqual(report["abstained_negatives"], 1)
        self.assertEqual(report["reviewed"]["passed"], 1)
        self.assertEqual(report["scorer_cases"], 0)
        self.assertIsNone(report["shared_estimated_usd"])
