"""Exercise review routing through the same FastAPI app as ordinary chat."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

with patch.dict(os.environ, MISTRAL_API_KEY="offline", OPENAI_API_KEY="offline"):
    from src.api import routes
    from src.core import memory
    from src.main import create_app


START = "/api/v1/review/start"
OPTIONS = "/api/v1/review/scenarios"
CHAT = "/api/v1/process"


def client(enabled):
    with patch.dict(os.environ, REVIEW_GRAPH_ENABLED=str(enabled)):
        return TestClient(create_app(metrics_path=None))


class ReviewRoutingTests(unittest.TestCase):
    def setUp(self):
        self.api = self.enterContext(client(True))
        self.session = uuid4()
        self.reset = "/api/v1/sessions/" + str(self.session)
        self.addCleanup(self.api.delete, self.reset)
        self.chat = memory.conversation(self.session)
        self.payload = dict(scenario="missing", session_id=str(self.session), request_id=str(uuid4()))
        self.graph = self.api.app.state.review_graph
        self.original_run = self.graph.run
        self.run_graph = self.enterContext(patch.object(self.graph, "run", wraps=self.original_run))
        self.agent = self.enterContext(patch.object(routes, "agent_executor")).ainvoke
        self.agent.side_effect = AssertionError("Unexpected agent call")
        self.transfer = self.enterContext(patch.object(routes, "execute_transfer",
                                                       side_effect=AssertionError("Unexpected transfer")))

    def test_only_explicit_starts_run_each_sample(self):
        self.chat.pending = memory.Transfer("alex", "linda")
        options = self.api.get(OPTIONS)
        self.assertEqual(options.json(), ["complete", "missing", "retry", "outage"])
        self.assertEqual(options.headers["cache-control"], "no-store")
        self.assertIsNotNone(self.chat.pending)
        self.run_graph.assert_not_called()
        for name, expected in (("missing", "needs_evidence"), ("complete", "draft"),
                               ("retry", "draft"), ("outage", "manual_review")):
            body = dict(self.payload, scenario=name, request_id=str(uuid4()))
            result = self.api.post(START, json=body)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["steps"][-1]["node"], expected)
            self.assertEqual(result.json()["scenario"], name)
            self.assertEqual(result.json()["request_id"], body["request_id"])
            self.assertNotIn("session_id", result.json())
            self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertEqual(self.run_graph.call_count, 4)
        self.assertFalse(self.chat.history.messages)
        self.agent.assert_not_called()
        self.transfer.assert_not_called()

    def test_disabled_or_invalid_start_does_not_consume_approval(self):
        self.chat.pending = memory.Transfer("alex", "linda")
        with client(False) as disabled:
            self.assertEqual(disabled.get(OPTIONS).json(), [])
            self.assertEqual(disabled.post(START, json=self.payload).status_code, 404)
        for bad in ({"text": "yes"}, {"scenario": "transfer"}, {"financial_source": "regulation"},
                    {"search_strategy": "semantic"}, {"session_id": None}, {"request_id": "invalid"}):
            self.assertEqual(self.api.post(START, json={**self.payload, **bad}).status_code, 422)
        self.run_graph.assert_not_called()
        self.assertIsNotNone(self.chat.pending)

    def test_review_wording_clarifies_without_running_a_graph_or_agent(self):
        for path in (CHAT, CHAT + "/structured"):
            reply = self.api.post(path, json={"text": "Can you review this loan application?"})
            self.assertEqual(reply.status_code, 200)
            self.assertIn("Review file", reply.text)
            if path != CHAT:
                self.assertEqual(reply.json()["status"], "NEEDS_INPUT")
                self.assertEqual(reply.json()["metadata"]["model_calls"], 0)
        self.run_graph.assert_not_called()
        self.agent.assert_not_called()

    def test_replay_cannot_consume_a_later_proposal_or_cross_routes(self):
        self.chat.pending = memory.Transfer("alex", "linda")
        self.chat.last_read_tool = "check_user_loans"
        self.chat.needs_workload_role = True
        result = self.api.post(START, json=self.payload)
        self.assertTrue(result.json()["transfer_cancelled"])
        self.assertIsNone(self.chat.pending)
        self.assertIsNone(self.chat.last_read_tool)
        self.assertFalse(self.chat.needs_workload_role)
        newer = memory.Transfer("tom", "linda")
        self.chat.pending = newer
        self.assertEqual(self.api.post(START, json=self.payload).json(), result.json())
        self.assertEqual(self.api.post(START, json=dict(self.payload, scenario="complete")).status_code, 409)
        chat = dict(self.payload, text="yes")
        del chat["scenario"]
        self.assertEqual(self.api.post(CHAT, json=chat).status_code, 409)
        self.assertIs(self.chat.pending, newer)
        self.run_graph.assert_called_once()
        self.assertEqual(self.api.delete(self.reset).status_code, 204)
        self.assertFalse(self.api.post(START, json=self.payload).json()["transfer_cancelled"])
        self.assertEqual(self.run_graph.call_count, 2)

    def test_chat_id_cannot_start_review_and_sessions_are_separate(self):
        chat = dict(self.payload, text="yes")
        del chat["scenario"]
        self.assertEqual(self.api.post(CHAT, json=chat).status_code, 200)
        self.chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.api.post(START, json=self.payload).status_code, 409)
        other = str(uuid4())
        self.addCleanup(self.api.delete, "/api/v1/sessions/" + other)
        reply = self.api.post(START, json=dict(self.payload, session_id=other))
        self.assertFalse(reply.json()["transfer_cancelled"])
        self.assertIsNotNone(self.chat.pending)

    def test_failure_expires_transfer_and_never_falls_back_to_chat(self):
        self.chat.pending = memory.Transfer("alex", "linda")
        self.run_graph.side_effect = RuntimeError("private diagnostic")
        result = self.api.post(START, json=self.payload)
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private", result.text)
        reply = self.api.post(CHAT, json=dict(text="yes", session_id=str(self.session)))
        self.assertIn("no pending transfer", reply.text)
        self.agent.assert_not_called()
        self.transfer.assert_not_called()

    def test_start_clears_pending_under_lock_before_concurrent_confirmation(self):
        self.chat.pending = memory.Transfer("alex", "linda")
        started, finish = Event(), Event()

        def pause(name):
            started.set()
            self.assertTrue(finish.wait(5))
            return self.original_run(name)

        self.run_graph.side_effect = pause
        with ThreadPoolExecutor(max_workers=2) as pool:
            review = pool.submit(self.api.post, START, json=self.payload)
            try:
                self.assertTrue(started.wait(3))
                self.assertTrue(self.chat.lock.locked())
                self.assertIsNone(self.chat.pending)
                yes = pool.submit(self.api.post, CHAT, json=dict(text="yes", session_id=str(self.session)))
            finally:
                finish.set()
            self.assertEqual(review.result(timeout=5).status_code, 200)
            self.assertIn("no pending transfer", yes.result(timeout=5).text)
        self.transfer.assert_not_called()
