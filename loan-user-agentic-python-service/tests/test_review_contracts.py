"""Exercise the boundaries with the actual graph and local, immutable evidence."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch
from uuid import uuid4

from pydantic import ValidationError

from src.review.evidence import EvidenceGraph, _checked_assessment
from src.review.graph import ReviewGraph
from src.review.public_contracts import (AssessmentInput, AssessmentOutput, Passage, Question,
                                         RetrievalInput, RetrievalOutput)
from src.review.supervisor import ReviewState, Supervisor


def case():
    return ReviewState(session_id=uuid4(), request_id=uuid4())


def sample_passage():
    return Passage.model_validate(dict(text="Reviewed extract", citation=dict(
        source_id="CFPB-1024.40", historical=False, edition="2023-04-19", anchor="b-2",
        authority="regulation", parent_anchors=[])))


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.question = Question(text="Which records?", source="regulation")
        supervisor = Supervisor("retrieve", 3)
        active = supervisor.supervise({"case": case()})["case"]
        task = active.assignment("retrieve")
        self.evidence = RetrievalOutput(task=task, source="regulation", candidates=(sample_passage(),))
        complete = active.complete(task, "passages_found", count=1)
        self.active = supervisor.supervise({"case": complete})["case"]

    def test_worker_gets_no_session_request_history_or_budget_controls(self):
        task = self.active.assignment("assess")
        request = AssessmentInput(task=task, question=self.question, evidence=self.evidence)
        fields = request.model_dump()
        self.assertEqual(set(fields), {"task", "question", "evidence"})
        self.assertEqual(set(fields["task"]), {"case_id", "worker", "revision", "attempt"})
        self.assertNotIn(str(self.active.session_id), str(fields))
        self.assertNotIn(str(self.active.request_id), str(fields))
        with self.assertRaises(ValidationError):
            RetrievalInput(task=task, question=self.question)
        with self.assertRaises(ValidationError):
            task.revision = 3
        with self.assertRaises(ValidationError):
            self.evidence.candidates[0].text = "Changed"

    def test_invalid_assessment_input_stops_before_dispatch(self):
        for change in (dict(case_id=uuid4()), dict(revision=2)):
            earlier = self.evidence.task.model_copy(update=change)
            stale = self.evidence.model_copy(update={"task": earlier})
            worker = Mock()
            update = _checked_assessment(worker)({"case": self.active, "question": self.question, "evidence": stale})
            worker.assert_not_called()
            self.assertFalse(update["case"].checks[-1].input_valid)
            self.assertNotIn("verified", update)

    def test_mismatched_output_is_rejected_after_dispatch(self):
        for change in (dict(case_id=uuid4()), dict(revision=2), dict(attempt=2)):
            task = self.active.assignment("assess").model_copy(update=change)
            worker = Mock(return_value={"task": task, "decision": "supported", "chosen": (0,)})
            update = _checked_assessment(worker)({"case": self.active, "question": self.question,
                                                  "evidence": self.evidence})
            worker.assert_called_once()
            self.assertTrue(update["case"].checks[-1].input_valid)
            self.assertFalse(update["case"].checks[-1].output_valid)
            self.assertNotIn("verified", update)

    def test_selection_is_strict_and_cannot_add_free_text_or_an_action(self):
        task = self.active.assignment("assess")
        for change in (dict(chosen=(False,)), dict(chosen=("0",)), dict(chosen=(0, 0)),
                       dict(decision="abstain"), dict(chosen=()), dict(answer="private value"),
                       dict(tool="transfer_loan")):
            with self.assertRaises(ValidationError) as error:
                AssessmentOutput.model_validate({"task": task, "decision": "supported", "chosen": (0,), **change})
            self.assertNotIn("private value", str(error.exception))

    def test_intake_cannot_hide_missing_items_or_return_extra_state(self):
        for extra in (dict(missing=()), dict(missing=("cash-flow summary",), decisions=[])):
            with (patch("src.review.graph._intake", lambda req: {"task": req.task, **extra}),
                  patch("src.review.graph._policy") as worker):
                steps = ReviewGraph().run("missing")
            self.assertEqual([s.node for s in steps], ["intake", "manual_review"])
            self.assertFalse(steps[0].check.output_valid)
            worker.assert_not_called()

    def test_sample_policy_cannot_reuse_previous_attempt_or_invent_success(self):
        def stale(request):
            first = request.task.model_copy(update={"attempt": 1})
            return {"task": first, "ready": request.task.attempt == 2}

        with patch("src.review.graph._policy", stale):
            steps = ReviewGraph().run("retry")
        self.assertEqual([s.node for s in steps], ["intake", "policy", "policy", "manual_review"])
        self.assertTrue(steps[1].check.output_valid)
        self.assertFalse(steps[2].check.output_valid)
        with patch("src.review.graph._policy", lambda req: {"task": req.task, "ready": True}):
            self.assertEqual(ReviewGraph().run("outage")[-1].node, "manual_review")

    def test_concurrent_cases_have_independent_state_and_no_identifiers_in_summary(self):
        def retrieve(request):
            return RetrievalOutput(task=request.task, source=request.question.source, candidates=(sample_passage(),))

        def assess(request):
            return AssessmentOutput(task=request.task, decision="supported", chosen=(0,))

        with patch("src.review.evidence._retrieve", retrieve), patch("src.review.evidence._assess", assess):
            graph = EvidenceGraph()
        requests = [(uuid4(), uuid4()) for _ in range(8)]

        def run(ids):
            return graph.run("Which records?", "regulation", session_id=ids[0], request_id=ids[1])

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(run, requests))
        self.assertEqual(len({state.case_id for _, state in results}), len(requests))
        for (answer, state), ids in zip(results, requests):
            self.assertEqual((state.session_id, state.request_id), ids)
            self.assertEqual(answer.status, "SUCCESS")
            self.assertEqual([check.worker for check in state.checks], ["retrieve", "assess"])
            for private in (*ids, state.case_id, "Which records?", "Reviewed extract"):
                self.assertNotIn(str(private), state.summary().model_dump_json())
