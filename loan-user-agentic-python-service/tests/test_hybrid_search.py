"""Check lexical ranking and LangChain fusion without any provider connections."""

import json
import unittest
from unittest.mock import patch

from evaluation import compare_hybrid
from src.rag import hybrid_search as hybrid
from src.rag.strategy import SearchStrategy, enabled_strategies


def passage(key, text="Same passage.", doc="TRAIN-001"):
    return {
        "chunk_id": str(key), "text": text, "document_id": doc, "heading": "Conditions",
        "title": "Guide", "version": "1.0", "department": "Training", "status": "active",
        "section": "1", "page": 2, "path": "guide.pdf", "effective_from": "2026-12-01",
        "effective_until": None,
    }


class HybridTests(unittest.TestCase):
    def test_server_choices_are_explicit_and_keep_the_semantic_default(self):
        self.assertEqual(enabled_strategies("semantic"), {SearchStrategy.SEMANTIC})
        self.assertEqual(enabled_strategies("keyword, hybrid, keyword"), {"semantic", "keyword", "hybrid"})
        for value in ("unsupported", "hybrid,", "", "all"):
            with self.assertRaises(ValueError):
                enabled_strategies(value)

    def test_tokenization_keeps_ids_amounts_and_negation(self):
        self.assertEqual(hybrid.terms("Is LOAN-POL-001 not USD 350,001?"),
                         ["loan-pol-001", "not", "usd", "350001"])
        self.assertNotEqual(hybrid.terms("350,000"), hybrid.terms("350,001"))
        self.assertEqual(hybrid.terms("v2.0 and 2.0")[-1], "2.0")

    def test_keyword_retrieval_respects_exact_identifiers_and_numeric_boundaries(self):
        docs = [passage(1, "USD 350,000", "LOAD-010"), passage(2, "USD 350,001", "LOAD-0100")]
        self.assertEqual([r["chunk_id"] for r in hybrid.bm25("load-010", docs)], ["1"])
        self.assertEqual([r["chunk_id"] for r in hybrid.bm25("350001", docs)], ["2"])
        self.assertGreater(hybrid.bm25("LOAD-010", docs[:1])[0]["bm25_score"], 0)

    def test_missing_or_empty_query_terms_do_not_pad_the_keyword_ranking(self):
        for query in ("?", "the and of", "nonexistent"):
            self.assertEqual(hybrid.bm25(query, [passage(1)]), [])
        self.assertEqual(hybrid.bm25("guide", []), [])

    def test_stable_keyword_ties_and_candidate_limit(self):
        docs = [passage(i) for i in range(30)]
        left = hybrid.bm25("conditions", docs)
        self.assertEqual(left, hybrid.bm25("Conditions", list(reversed(docs))))
        self.assertEqual(len(left), hybrid.DEPTH)
        self.assertEqual(left[-1]["rank"], hybrid.DEPTH)

    def test_rrf_uses_ranks_and_deduplicates_by_chunk_id_even_for_identical_text(self):
        dense = [dict(passage(1), rank=1, score=0.99), dict(passage(2), rank=2, score=0.1)]
        lexical = [dict(passage(3), rank=1, bm25_score=100), dict(passage(2), rank=2, bm25_score=1)]
        rows = hybrid.fuse(dense, lexical)
        self.assertEqual([row["chunk_id"] for row in rows], ["2", "1", "3"])
        self.assertEqual((rows[0]["dense_rank"], rows[0]["bm25_rank"]), (2, 2))
        self.assertIsNone(rows[1]["bm25_rank"])
        self.assertIsNone(rows[2]["dense_rank"])
        self.assertNotIn("score", rows[0])
        self.assertNotIn("bm25_score", rows[0])
        self.assertEqual(rows[0]["page"], 2)

    def test_empty_keyword_leg_preserves_dense_order(self):
        rows = [dict(passage(2), rank=1), dict(passage(1), rank=2)]
        self.assertEqual([r["chunk_id"] for r in hybrid.fuse(rows, [])], ["2", "1"])

    def test_comparison_keeps_labels_out_of_retrieval_and_scores_pool_separately(self):
        match = dict(passage("hit", "The complete rule."), rank=6)
        report = {
            "as_of": "2026-12-13", "eligible": 8, "candidate_counts": {"union": 8},
            "embedding_requests": 1, "embedding_prompt_tokens": 10, "pool": [match],
            "results": {"bm25": [], "dense": [], "rrf": []},
        }
        case = {"question": "What is the rule?", "as_of": report["as_of"]}
        with patch.object(hybrid, "run", return_value=report) as run:
            row = compare_hybrid.measure(case, [dict(match, anchor="complete rule")], live=True)
        run.assert_called_once_with(case["question"], as_of=case["as_of"], live=True, include_pool=True)
        self.assertEqual(row["found_in_pool"], 1)
        self.assertEqual(row["rankings"]["rrf"]["recall_at_5"], 0)
        self.assertNotIn("complete rule", json.dumps(row))
