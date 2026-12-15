"""No live clients, saved rankings or local embeddings required."""

import unittest
from unittest.mock import patch

from evaluation import answer_validation as validation


class AnswerValidationTests(unittest.TestCase):
    def setUp(self):
        self.scope = self.enterContext(patch.object(validation.search, "prepare_scope")).return_value
        self.scope.when = "2026-11-30"
        self.scope.chunks = {key: {"text": "trusted " + key} for key in "abcde"}
        self.enterContext(patch.object(validation.search, "passage", side_effect=lambda chunk: chunk))
        self.client = self.enterContext(patch.object(validation.chat, "client", return_value=(object(), object())))
        self.answer = self.enterContext(patch.object(validation.retriever, "_answer_from_passages"))
        self.case = {"as_of": self.scope.when, "refined": {"chunk_ids": list("ebcda")},
                     "question": "untrusted question", "text": "untrusted passage"}
        self.report = {"wording": "accuracy_validation", "cases": {"08": self.case}}

    def test_preview_does_not_call_provider(self):
        for version in ("v2", "v3", "v4", "v5", "v6"):
            result = validation.evaluate(self.report, "08", version)
            self.assertEqual(result["prompt_version"], version)
            self.assertEqual(result["chat_requests"], 0)
            self.assertEqual(result["chunk_ids"], list("ebcda"))
            self.assertNotIn("text", result)
        self.client.assert_not_called()
        self.answer.assert_not_called()

    def test_v4_evaluation_uses_the_same_ordered_passages_and_new_contract(self):
        self.answer.return_value = {"status": "answered", "chat_requests": 1}
        validation.evaluate(self.report, "08", "v4", live=True)
        self.assertEqual(self.answer.call_args.args[2], [self.scope.chunks[k] for k in "ebcda"])
        self.assertEqual(self.answer.call_args.args[3], "v4")
        self.client.assert_called_once()

    def test_live_uses_reviewed_question_and_local_passages_in_rank_order(self):
        self.answer.return_value = {"status": "answered", "chat_requests": 1}
        result = validation.evaluate(self.report, "08", "v2", live=True)
        self.assertEqual(result["chat_requests"], 1)
        self.answer.assert_called_once()
        question, date, passages, version, *_ = self.answer.call_args.args
        self.assertNotEqual(question, self.case["question"])
        self.assertEqual(date, self.scope.when)
        self.assertEqual(passages, [self.scope.chunks[k] for k in "ebcda"])
        self.assertEqual(version, "v2")

    def test_wrong_scope_incomplete_duplicate_and_unknown_ids_fail_before_chat(self):
        for ids in ("abcde", "abcd", "abcda", "abcdz"):
            with self.subTest(ids=ids), self.assertRaises((ValueError, KeyError)):
                self.case["as_of"] = "2026-12-13" if ids == "abcde" else self.scope.when
                self.case["refined"]["chunk_ids"] = list(ids)
                validation.evaluate(self.report, "08", "v3", live=True)
        self.client.assert_not_called()
        self.answer.assert_not_called()
