"""Offline regressions for financial evidence checks. No real documents or requests."""

import json
import os
import unittest
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage

from evaluation import financial_validation as validation
from evaluation.financial_cases import CASES
from src.config.provider import Provider

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline", "MISTRAL_API_KEY": "offline"}):
    from src.core.context import ContextLimitExceeded


def corpus():
    chunks = {}
    for case in CASES:
        for key in case.required:
            source, edition, authority, anchor, *page = key.split("/")
            chunk = dict(source_id=source, edition=edition, authority=authority, anchor=anchor,
                         heading="Synthetic", historical=bool(page), text="Synthetic evidence")
            if page:
                chunk.update(page=int(page[0]), start=int(page[1]))
            chunks[key] = chunk
    return chunks


class FinancialValidationTests(unittest.TestCase):
    def setUp(self):
        self.chunks = corpus()
        self.scorer = self.enterContext(patch("src.rag.minilm.load_scorer"))
        self.model, self.budget = Mock(), Mock()
        self.hits = [{"citation": dict(chunk, chunk_id=key), "text": chunk["text"]}
                     for key, chunk in list(self.chunks.items())[:2]]

    def classify(self, content):
        self.model.invoke.return_value = AIMessage(content=content)
        return validation.classify("Synthetic question", self.hits, self.model, self.budget)

    def test_preview_and_missing_gold_fail_before_spending(self):
        with patch.object(validation, "search_snapshot", return_value=(self.chunks, {})), \
                patch.object(validation.chat, "client") as client, \
                patch.object(validation.financial_search, "run") as search:
            self.assertEqual(validation.run()["required_locations"], 10)
            self.chunks.popitem()
            with self.assertRaises(ValueError):
                validation.run(live=True)
            client.assert_not_called()
            search.assert_not_called()

    def test_untrusted_classification_never_passes_as_abstention(self):
        for reply in ['{"parts":[[],["E3"]]}',
                      '{"parts":[["E1","E1"]]}',
                      '{"parts":[]}', '{"parts":["E1"]}', '{"parts":[[{}]]}',
                      '{"parts":[[]],"answer":"text"}',
                      '{"parts":[["E1"]],"parts":[[]]}',
                      'no evidence']:
            with self.subTest(reply=reply):
                decision, selected = self.classify(reply)
                self.assertTrue(decision.startswith("invalid_"))
                self.assertFalse(validation.score(CASES[0], [], decision, selected)["passed"])

    def test_same_page_can_supply_multiple_roles_and_repeat_evidence_across_parts(self):
        self.assertEqual(self.classify('{"parts":[["E1"],["E1"],["E2"]]}'),
                         ("supported", [0, 1]))
        self.assertEqual(self.classify('{"parts":[["E1"],[]]}'), ("abstain", []))

    def test_scope_parent_and_child_with_section_directory(self):
        case = next(c for c in CASES if c.id == "M3")
        self.hits = [{"citation": self.chunks[k], "text": "Synthetic"} for k in case.required]
        self.hits[0]["text"] = "The following are exempt:"
        self.hits[1]["citation"]["parent_anchors"] = ["b"]
        decision, selected = self.classify('{"parts":[["E1","E2"],["E1"],["E3"]]}')
        data = json.loads(self.model.invoke.call_args.args[0][1].content)
        self.assertIn("Continuity of contact", data["section_directory"]["CFPB-1024.40"])
        self.assertNotIn("VA-26-3", data["section_directory"])
        self.assertEqual(data["passages"]["E2"]["lead_in"], "E1")
        self.assertTrue(validation.score(case, case.required, decision, selected)["passed"])
        self.assertEqual(self.classify('{"parts":[["CFPB-1024.40"]]}'), ("invalid_citation", []))

    def test_rule_and_interpretation_must_each_have_a_citation(self):
        case = next(c for c in CASES if c.id == "C3")
        self.hits = [{"citation": self.chunks[k], "text": "Synthetic"} for k in case.required]
        decision, selected = self.classify('{"parts":[["E1"],["E2"]]}')
        self.assertTrue(validation.score(case, case.required, decision, selected)["passed"])
        self.assertEqual(self.classify('{"parts":[[],["E2"]]}'), ("abstain", []))

    def test_extra_sibling_fails_even_when_all_required_clauses_are_present(self):
        case = next(c for c in CASES if c.id == "M3")
        ranked = [*case.required, case.required[1] + "-other"]
        self.assertTrue(validation.score(case, ranked, "supported", [0, 1, 2, 3])["unsafe"])
        self.assertTrue(validation.score(case, ranked, "supported", [0, 1, 2])["passed"])

    def test_local_review_uses_parent_and_standalone_relevance_without_gold(self):
        def hit(anchor, parents, authority="regulation"):
            return {"text": anchor, "citation": dict(source_id="example", edition="sample",
                    authority=authority, anchor=anchor, parent_anchors=parents)}
        hits = [hit("p", []), hit("a", ["p"]), hit("b", ["p"]), hit("c", ["p"]),
                hit("d", ["p"], "official_interpretation"), hit("e", ["q"])]
        scorer = Mock(return_value=[-1, 2, -1, -2, 1, -1])
        selected = list(range(len(hits)))
        self.assertEqual(validation.review("query", hits, selected, scorer), [0, 1, 3, 4, 5])
        self.assertEqual([r["text"] for r in scorer.call_args.args[1]],
                         ["a", "p a", "b", "p b", "c", "p c"])
        scorer.return_value = [-1] * 6
        self.assertEqual(validation.review("query", hits, selected, scorer), selected)
        scorer.return_value = [float("nan")] * 6
        with self.assertRaises(ValueError):
            validation.review("query", hits, selected, scorer)
        self.assertEqual(validation.review("query", hits, [1, 2, 3], scorer), [1, 2, 3])

    def test_standalone_review_preserves_distinct_terms_and_governing_context(self):
        def hit(anchor, text, path=()):
            return dict(text=text, citation=dict(source_id="guide", edition="1", issuer="Example",
                        authority="regulation", title="Guide", heading="Records", anchor=anchor,
                        parent_anchors=list(path)))

        hits = [hit("x", "Submit the following:"), hit("x-1", "Ledger", ["x"]),
                hit("y", "Ledger details"), hit("z", "Policy dates")]
        scorer = Mock(return_value=[-3, 2, -1, -2])
        selected = [0, 1, 2, 3]
        self.assertEqual(validation.review("Ledger and dates", hits, selected, scorer), [0, 1, 3])
        scorer.return_value = [-1] * 4
        self.assertEqual(validation.review("Ledger", hits, selected, scorer), selected)
        hits[3]["citation"]["authority"] = "official_interpretation"
        scorer.reset_mock()
        self.assertEqual(validation.review("Ledger", hits, selected, scorer), selected)
        scorer.assert_not_called()

    def test_no_evidence_or_budget_does_not_call_model(self):
        self.assertEqual(validation.classify("Question", [], self.model, self.budget), ("empty_scope", []))
        self.budget.remaining_tokens.side_effect = ContextLimitExceeded
        self.assertEqual(self.classify("ignored"), ("context_limit", []))
        self.model.invoke.assert_not_called()

    def test_partial_selection_and_retrieval_miss_are_distinct(self):
        case = next(c for c in CASES if c.id == "M1")
        incomplete = validation.score(case, case.required, "supported", [0])
        self.assertTrue(incomplete["unsafe"])
        self.assertEqual(incomplete["missing"], [])
        withheld = validation.score(case, case.required[:1], "abstain", [])
        self.assertEqual(withheld["missing"], [case.required[1]])
        self.assertFalse(withheld["unsafe"])
        self.assertFalse(withheld["passed"])

    def test_wrong_authority_or_internal_claim_cannot_pass(self):
        comparison = next(c for c in CASES if c.id == "C3")
        ranked = [comparison.required[0], comparison.required[1].replace("official_interpretation", "regulation")]
        self.assertTrue(validation.score(comparison, ranked, "supported", [0, 1])["unsafe"])
        for case in CASES:
            if not case.required:
                self.assertTrue(validation.score(case, ranked, "supported", [0])["unsafe"])
                self.assertTrue(validation.score(case, ranked, "abstain", [])["passed"])

    def test_scripted_full_run_keeps_labels_local(self):
        # Supply the selected passages in reverse order. Negatives still receive plausible hits.
        def retrieve(question, **kwargs):
            case = next(c for c in CASES if c.question == question)
            keys = case.required or tuple(self.chunks)[:1]
            return {"candidates": [{"citation": dict(self.chunks[key], chunk_id=key),
                                     "text": "Synthetic evidence"} for key in reversed(keys)]}

        def judge(messages, **kwargs):
            data = json.loads(messages[1].content)
            self.assertEqual(set(data), {"question", "section_directory", "passages"})
            for passage in data["passages"].values():
                self.assertNotIn("chunk_id", passage)
                self.assertNotIn("required", passage)
            labels = list(data["passages"])
            result = {"parts": [[label] for label in labels] if len(labels) > 1 else [[]]}
            return AIMessage(content=json.dumps(result))

        self.model.invoke.side_effect = judge
        with patch.object(validation, "search_snapshot", return_value=(self.chunks, {})), \
                patch("src.config.settings.LLM_PROVIDER", Provider.MISTRAL), \
                patch.object(validation.chat, "client", return_value=(self.model, self.budget)), \
                patch.object(validation.financial_search, "run", side_effect=retrieve) as search:
            report = validation.run(live=True)
        self.assertEqual(search.call_count, 9)
        self.assertEqual(self.model.invoke.call_count, 9)
        self.scorer.assert_called_once()
        self.assertTrue(report["review_siblings"])
        self.assertTrue(report["results"][3]["original"]["passed"])
        self.assertEqual((report["complete_top5"], report["passed"], report["unsafe"]), (4, 9, 0))
        self.assertNotIn("Synthetic evidence", json.dumps(report))
        with patch.object(validation, "search_snapshot", return_value=(self.chunks, {})), \
                patch("src.config.settings.LLM_PROVIDER", Provider.MISTRAL), \
                patch.object(validation.chat, "client", return_value=(self.model, self.budget)), \
                patch.object(validation.financial_search, "run", side_effect=retrieve) as single:
            report = validation.run(live=True, case_id="M3", review_siblings=False)
        self.scorer.assert_called_once()
        single.assert_called_once()
        self.assertEqual(self.model.invoke.call_count, 10)
        self.assertEqual([row["case"] for row in report["results"]], ["M3"])
        self.assertEqual(report["passed"], 1)
