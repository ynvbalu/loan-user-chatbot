"""Offline regression tests. No source documents, network calls or model files required."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import tiktoken

from evaluation import financial_experiment as experiment
from evaluation.financial_cases import Case
from evaluation.financial_windows import Budget, coverage, origin, passages, units, windows
from src.rag.mistral_embeddings import DIMENSIONS, EmbeddingBatch

ENCODER = tiktoken.Encoding(name="experiment-test-bytes", pat_str=r"(?s).+",
                            mergeable_ranks={bytes([i]): i for i in range(256)}, special_tokens={})


def paragraph(anchor="a", text="First. Next. Last. More.", **changes):
    return dict(dict(source_id="CFPB-1024.40", edition="2023-04-19", authority="regulation",
                     anchor=anchor, prefix="document", text=text, start=0, end=len(text),
                     classification="financial-reference", heading="Rule", historical=False,
                     parent_anchors=[], url="https://example.invalid/", chunk_id=anchor), **changes)


class WindowsTest(unittest.TestCase):
    def test_semantic_break_uses_largest_gap_and_reconstructs_source(self):
        row = paragraph()
        vectors = {"First.": [1, 0], "Next.": [0, 1], "Last.": [0, 1], "More.": [1, 0]}
        budget = Budget(14, 2, 0)
        fixed = list(windows(row, ENCODER, None, budget))
        semantic = list(windows(row, ENCODER, vectors, budget))
        self.assertEqual(fixed[0]["end"], 14)
        self.assertEqual(semantic[0]["end"], 7)
        for chunks in (fixed, semantic):
            self.assertEqual(list(passages(chunks))[0]["text"], row["text"])
            for c in chunks:
                self.assertEqual(c["text"], row["text"][c["start"]:c["end"]])
                self.assertLessEqual(c["token_count"], 14)
                self.assertLessEqual(c["overlap_tokens"], 2)

    def test_sentence_markers_and_unicode_fallback(self):
        text = "1. One sentence.\n2. Next sentence."
        self.assertEqual([s for _, s in units(text)], ["1. One sentence.", "2. Next sentence."])
        row = paragraph(text="é" * 33)
        chunks = list(windows(row, ENCODER, {row["text"]: [1, 0]}, Budget(9, 2, 0)))
        self.assertEqual(list(passages(chunks))[0]["text"], row["text"])
        self.assertEqual(chunks[0]["boundary"], "fixed")

    def test_inconsistent_overlap_fails(self):
        with self.assertRaises(ValueError):
            list(passages([paragraph(text="abc"), paragraph(text="xyz", start=1, end=4)]))

    def test_scoring_handles_new_offsets_gaps_and_wrong_page(self):
        row = paragraph(page=19)
        ref = origin(row)
        labels = {"a": (ref, 2, 8), "b": (ref, 9, 12)}
        self.assertEqual(coverage(labels, labels, [row]), (["a", "b"], 0))
        self.assertEqual(coverage(labels, labels, [dict(row, page=18)]), ([], 1))
        left = dict(row, end=5)
        self.assertEqual(coverage(labels, labels, [left, dict(row, start=6)])[0], ["b"])
        self.assertEqual(coverage(labels, labels, [dict(row, start=5), left])[0], ["a", "b"])


class ExperimentTest(unittest.TestCase):
    def setUp(self):
        self.case = Case("T01", "authority", "CFPB", "Which rule?", ("label",))
        self.chunks = [paragraph("a"), paragraph("b"), paragraph("z", authority="official_interpretation")]
        self.index = (self.chunks, experiment.normalize([[1, 0], [0, 1], [1, 0]]))

    def test_scoped_ranking_then_reranking_before_classifier(self):
        pool = experiment.rank(self.case, self.index, [1, 0])
        self.assertEqual([p["citation"]["anchor"] for p in pool], ["a", "b"])
        labels = {"label": (origin(self.chunks[1]), 0, 5)}
        scorer = Mock(return_value=[0, 1])
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "offline", "OPENAI_API_KEY": "offline"}), \
                patch.object(experiment.financial_evidence, "classify", return_value=("supported", [0])) as classify:
            row = experiment.evaluate(self.case, "B", pool, {c["chunk_id"]: c for c in self.chunks},
                                      labels, scorer, (None, None, None), dict(ms=1, rank_ms=2, tokens=3))
        self.assertEqual(classify.call_args.args[1][0]["citation"]["anchor"], "b")
        self.assertEqual(pool[0]["citation"]["anchor"], "a")
        self.assertTrue(row["passed"])
        self.assertIn("2023-04-19", row["answer"])

    def test_once_per_case_embedding_four_decisions_then_resume(self):
        with TemporaryDirectory() as folder, patch.object(experiment, "HOLDOUT", [self.case]), \
                patch.object(experiment, "embedding_key", return_value="offline"), \
                patch.object(experiment, "embed_batch", return_value=EmbeddingBatch(
                    "test", [[1.0] * DIMENSIONS], 2)) as embed, patch.object(experiment, "rank") as rank, \
                patch.object(experiment, "evaluate", return_value={"decision": "abstain", "total_ms": 1}) as score:
            path = Path(folder) / "results.json"
            indexes = dict(fixed=self.index, semantic=self.index)
            for _ in range(2):
                self.assertEqual(experiment.execute(indexes, {}, None, None, path, {}), 4)
            self.assertEqual(embed.call_count, 1)
            self.assertEqual(rank.call_count, 2)
            self.assertEqual([call.args[1] for call in score.call_args_list], list("ABCD"))
            with self.assertRaises(ValueError):
                experiment.restore(path, {"changed": True})

    def test_offline_default_does_not_load_reranker_or_embed(self):
        with patch.object(experiment, "reviewed_chunks", return_value=[paragraph()]), \
                patch.object(experiment, "preflight"), patch.object(experiment, "offline_encoder", return_value=ENCODER), \
                patch.object(experiment, "minilm") as mini, patch.object(experiment, "embed_texts") as embed:
            mini.ASSETS = {}
            self.assertEqual(experiment.run()["rows"], 60)
            mini.load_scorer.assert_not_called()
            embed.assert_not_called()


class ReportTest(unittest.TestCase):
    def test_rebuild_shortlist_prompt_and_answer_before_scoring(self):
        from evaluation import financial_report as report
        case = Case("T01", "unsupported", "CFPB", "Which email address?", ())
        chunks = [paragraph("a"), paragraph("b")]
        pool = experiment.rank(case, (chunks, experiment.normalize([[1, 0], [0, 1]])), [1, 0])
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "offline", "OPENAI_API_KEY": "offline"}), \
                patch.object(experiment.financial_evidence, "classify", return_value=("abstain", [])):
            row = experiment.evaluate(case, "A", pool, {c["chunk_id"]: c for c in chunks}, {},
                                      None, (None, None, None), dict(ms=1, rank_ms=2, tokens=3))
        row["model_calls"] = 1
        lookup = {experiment.short(c): c for c in chunks}
        def verify(**changes):
            return report.verify_row(case, "A", dict(row, **changes), lookup, {}, row["dense"])
        self.assertEqual(verify(), 0)
        for change in ({"sent": row["sent"][::-1]}, {"answer": "No evidence. Extra claim."},
                       {"prompt": "unverified"}, {"eligible": ["E2"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(**change)

    def test_offline_export_never_falls_back_to_live(self):
        with TemporaryDirectory() as folder, patch.object(experiment.refresh, "_generate") as generate:
            with self.assertRaises(ValueError):
                experiment.embed_texts(Path(folder) / "missing.json", ["test"], cached_only=True)
            generate.assert_not_called()

    def test_invalid_outputs_do_not_count_as_abstentions_or_zero_cost(self):
        from evaluation.financial_report import summarize
        positive = dict(required=["A", "B"], retrieved=["A", "B"], cited=["A"], passed=False,
                        selected=["one"], decision="supported", direct=1, total_ms=50, rerank_ms=0,
                        input_tokens=20, output_tokens=4, chat_usd=0.1)
        negative = dict(positive, required=[], cited=[], selected=[], retrieved=[], decision="invalid_shape",
                        direct=0, total_ms=110, chat_usd=None)
        report = summarize([positive, negative])
        self.assertEqual(report["cited_mean"], .5)
        self.assertEqual(report["retrieved_mean"], 1)
        self.assertEqual(report["p95_ms"], 110)
        self.assertEqual(report["abstained"], 0)
        self.assertIsNone(report["chat_usd"])

    def test_reject_missing_cases_and_mismatched_citations(self):
        from evaluation.financial_report import verified_rows, verify_row
        with self.assertRaises(ValueError):
            list(verified_rows({"rows": {}, "queries": {}}, {}, {}))
        case = Case("T01", "authority", "CFPB", "Which rule?", ("label",))
        row = dict(case="T01", mode="A", scope="regulation", model_calls=1, required=["label"],
                   dense=["x"], ranked=["x"], sent=["x"], selected=["x"], decision="supported",
                   answer="2023-04-19 incorrect quote")
        with self.assertRaisesRegex(ValueError, "Citation"):
            verify_row(case, "A", row, {"x": paragraph()}, {}, ["x"])
