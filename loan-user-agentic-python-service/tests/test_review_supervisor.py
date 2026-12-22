"""Control flow depends only on the current run's observations and budgets."""

import unittest
from time import monotonic
from unittest.mock import patch

from src.core.turn_deadline import Deadline, deadline
from src.review.graph import ReviewGraph
from src.review.supervisor import Decision, Observation, Supervisor


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.public = Supervisor("retrieve", max_steps=3)
        self.start = self.public.decide((), None)
        self.found = Observation("retrieve", "passages_found")

    def test_wrong_workflow_and_skipped_workers_cannot_authorize_citations(self):
        assess = self.public.decide((self.start,), self.found)
        for history, event in (
            ((), self.found),
            ((self.start,), Observation("retrieve", "verified")),
            ((assess,), Observation("assess", "verified")),
            ((self.start, Decision(step="assess", reason="unsupported")), Observation("assess", "verified")),
            ((Decision(step="intake", reason="sample_selected"),), Observation("intake", "file_complete")),
        ):
            with self.subTest(history=history):
                self.assertEqual(self.public.decide(history, event),
                                 Decision(step="manual_review", reason="invalid_transition"))

    def test_terminal_outcomes_cannot_reopen(self):
        for step in ("cite", "insufficient", "draft", "manual_review", "needs_evidence"):
            with self.subTest(step=step), self.assertRaises(ValueError):
                self.public.decide((Decision(step=step, reason="verified"),), self.found)

    def test_no_progress_or_stale_attempt_stops_instead_of_repeating_work(self):
        sample = Supervisor("intake", max_steps=4)
        history = (sample.decide((), None),)
        history += (sample.decide(history, Observation("intake", "file_complete")),)
        timeout = Observation("policy", "policy_timeout")
        history += (sample.decide(history, timeout),)
        for stale in (None, timeout, Observation("intake", "file_complete"), Observation("policy", "policy_ready", 1)):
            self.assertEqual(sample.decide(history, stale), Decision(step="manual_review", reason="no_progress"))
        self.assertEqual(sample.decide(history, Observation("policy", "policy_timeout", 2)).reason,
                         "retry_exhausted")

    def test_expired_or_closed_deadline_blocks_dispatch_in_the_isolated_context(self):
        graph = ReviewGraph()
        for limit in (Deadline(monotonic() - 1), Deadline(monotonic() + 60, closed=True)):
            token = deadline.set(limit)
            try:
                with self.assertRaises(TimeoutError):
                    graph.run("retry")
            finally:
                deadline.reset(token)

    def test_sample_step_budget_stops_before_a_draft(self):
        with patch("src.review.graph.SUPERVISOR", Supervisor("intake", max_steps=2)):
            steps = ReviewGraph().run("complete")
        self.assertEqual([s.node for s in steps], ["intake", "policy", "manual_review"])
        self.assertIn("Step limit", steps[-1].detail)
