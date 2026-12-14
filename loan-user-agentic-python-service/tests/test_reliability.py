"""Offline tests for the per-turn deadline and external request policy."""
import asyncio
import os
import threading
import unittest
from unittest.mock import Mock, call, patch
from uuid import uuid4

import requests
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessageChunk
from langchain_openai import ChatOpenAI

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.main import create_app
    from src.api import routes
    from src.config import settings
    from src.core import agent, backend_client as backend, memory, tools
    from src.core.models import UserInput


def response(status, body=None):
    result = Mock(status_code=status)
    result.json.return_value = body
    return result


class BackendTest(unittest.TestCase):
    def setUp(self):
        self.http = self.enterContext(patch.object(backend, "requests"))
        self.sleep = self.enterContext(patch.object(backend, "sleep"))
        self.clock = self.enterContext(patch("src.core.turn_deadline.monotonic", return_value=10))
        self.limit = backend.Deadline(15)
        self.addCleanup(backend.deadline.reset, backend.deadline.set(self.limit))
        self.enterContext(patch.object(backend, "BACKEND_READ_ATTEMPTS", 3))

    def test_read_timeouts_and_transient_statuses(self):
        for failure in (requests.Timeout(), *(response(n) for n in (429, 500, 502, 503, 504))):
            with self.subTest(failure=failure):
                self.http.reset_mock()
                self.sleep.reset_mock()
                self.http.get.side_effect = [failure, failure, response(200, 4)]
                self.assertEqual(backend.read("url").json(), 4)
                self.assertEqual(self.http.get.call_count, 3)
                self.assertEqual(self.sleep.call_args_list, [call(0.1), call(0.2)])
                self.http.get.assert_called_with("url", timeout=(3, 5), allow_redirects=False)

    def test_exhaustion_and_backoff_cap(self):
        self.http.get.return_value = response(503)
        with patch.object(backend, "BACKEND_READ_ATTEMPTS", 7), self.assertRaises(RuntimeError):
            backend.read("url")
        self.assertEqual(self.http.get.call_count, 7)
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [0.1, 0.2, 0.4, 0.8, 1, 1])

    def test_permanent_failures_are_not_retried(self):
        for code in (302, 400, 401, 404, 409, 422, 501):
            with self.subTest(code=code):
                self.http.get.reset_mock()
                self.http.get.return_value = response(code)
                if code == 404:
                    self.assertEqual(backend.read("url").status_code, 404)
                else:
                    with self.assertRaises(ValueError):
                        backend.read("url")
                self.http.get.assert_called_once()
        self.sleep.assert_not_called()

    def test_backoff_does_not_exceed_remaining_time(self):
        self.limit.expires = 10.05
        self.http.get.side_effect = requests.Timeout()
        with self.assertRaises(TimeoutError):
            backend.read("url")
        self.http.get.assert_called_once()
        self.sleep.assert_not_called()

    def test_slow_preflight_blocks_transfer(self):
        self.clock.side_effect = [10, 11, 12, 15]
        self.http.get.side_effect = [response(200, True), response(200, {"hasLoans": True, "loanCount": 1})]
        self.assertIn("Failed", tools.execute_transfer("alex", "linda"))
        self.http.post.assert_not_called()

    def test_write_timeout_never_replays_or_follows_redirect(self):
        for method, send in (("PUT", self.http.put), ("POST", self.http.post)):
            with self.subTest(method=method):
                send.side_effect = requests.Timeout()
                with self.assertRaises(requests.Timeout):
                    backend.write(method, "url", {})
                send.assert_called_once_with("url", json={}, timeout=(3, 5), allow_redirects=False)

    def test_status_must_be_confirmed_by_backend(self):
        with patch.object(tools, "llm") as model:
            model.invoke.return_value.content = '{"username":"alex","oooStatus":true}'
            for result in (requests.Timeout(), response(503), response(200, {}),
                           response(200, {"oooStatus": False}), response(200, {"oooStatus": "true"})):
                self.http.put.reset_mock()
                self.http.put.side_effect = [result]
                answer = tools.set_user_ooo.invoke({"input_str": "Mark Alex as OOO"})
                self.assertIn("Check the current availability", answer)
                self.http.put.assert_called_once()

    def test_malformed_counts_are_not_observations(self):
        for data in (True, -1, {}, {"count": "private-marker"}):
            self.http.get.reset_mock()
            self.http.get.return_value = response(200, data)
            with self.assertRaises(ValueError), self.assertLogs(tools.logger) as logs:
                tools.get_user_count.invoke({})
            self.assertNotIn("private-marker", str(logs.output))
            self.http.get.assert_called_once()

    def test_transfer_errors_do_not_echo_backend_text(self):
        for code in (404, 409, 503):
            self.http.post.reset_mock()
            self.http.get.side_effect = [response(200, True), response(200, {"hasLoans": True, "loanCount": 1})]
            self.http.post.return_value = response(code, {"message": "private-marker"})
            answer = tools.execute_transfer("alex", "linda")
            self.assertNotIn("private-marker", answer)
            self.assertNotIn("Successfully", answer)
            self.http.post.assert_called_once()

    def test_transfer_timeout_reports_uncertainty(self):
        self.http.get.side_effect = [
            response(200, True), response(200, {"hasLoans": True, "loanCount": 1}),
        ]
        self.http.post.side_effect = requests.Timeout()
        answer = tools.execute_transfer("alex", "linda")
        self.assertIn("may have completed", answer)
        self.assertIn("assignments", answer)
        self.http.post.assert_called_once()

    def test_extraction_exceeding_deadline_cannot_start_a_write(self):
        def delayed(*args, **kwargs):
            self.clock.return_value = self.limit.expires + 1
            return Mock(content='{"username":"alex","oooStatus":true}')

        with patch.object(tools, "llm") as model:
            model.invoke.side_effect = delayed
            tools.set_user_ooo.invoke({"input_str": "Mark Alex as OOO"})
            model.invoke.assert_called_once()
            self.http.put.assert_not_called()

    def test_timeouts_must_be_positive_and_finite(self):
        for value in ("0", "-1", "nan", "inf"):
            with patch.dict(os.environ, {"TEST_SECONDS": value}), self.assertRaises(ValueError):
                settings._seconds("TEST_SECONDS", 1)

    def test_validation_does_not_echo_input(self):
        with TestClient(create_app(metrics_path=None)) as client:
            result = client.post("/api/v1/process", json={"session_id": "private-marker", "text": "test"})
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("private-marker", result.text)

    def test_model_is_bounded_without_sdk_retries(self):
        self.assertEqual(tools.llm.request_timeout, settings.MODEL_TIMEOUT_SECONDS)
        self.assertEqual(tools.llm.max_retries, 0)


class DeadlineTest(unittest.IsolatedAsyncioTestCase):
    async def test_parser_errors_stop_at_configured_cap(self):
        calls = []

        async def invalid(model, prompt, *args, **kwargs):
            calls.append(1)
            yield AIMessageChunk(content="", invalid_tool_calls=[{
                "id": "bad", "name": "get_user_count", "args": "{", "error": "invalid",
            }])

        with patch.object(ChatOpenAI, "astream", invalid), patch.object(agent, "AGENT_MAX_ITERATIONS", 2):
            result = await agent.create_agent().ainvoke({"input": "Count users"})
        self.assertEqual(len(calls), 2)
        self.assertIn("stopped", result["output"].lower())

    async def test_slow_model_does_not_replay_turn(self):
        async def wait(*args):
            await asyncio.Event().wait()

        with patch.object(routes, "TURN_TIMEOUT_SECONDS", 0.05), \
                patch("langchain_classic.agents.AgentExecutor.ainvoke", side_effect=wait) as model:
            answer = await routes.process_input(UserInput(text="Count users"))
        self.assertIn("timed out", answer)
        model.assert_awaited_once()
        self.assertIsNone(backend.deadline.get())

    async def test_confirmation_timeout_warns_and_consumes_approval(self):
        session = uuid4()
        chat = memory.conversation(session)
        chat.pending = memory.Transfer("alex", "linda")
        release = threading.Event()

        def blocked(*args, **kwargs):
            release.wait(2)
            return response(200)

        with patch.object(routes, "TURN_TIMEOUT_SECONDS", 0.2), patch.object(backend, "requests") as http:
            http.get.side_effect = [response(200, True), response(200, {"hasLoans": True, "loanCount": 1})]
            http.post.side_effect = blocked
            try:
                answer = await routes.process_input(UserInput(text="Yes", session_id=session))
                self.assertIn("may have completed", answer)
                self.assertIsNone(chat.pending)
                http.post.assert_called_once()
            finally:
                release.set()
                await memory.clear_conversation(session)

    async def test_model_failure_is_redacted(self):
        with patch("langchain_classic.agents.AgentExecutor.ainvoke", side_effect=ValueError("private-marker")), \
                self.assertLogs(routes.logger) as logs, self.assertRaises(routes.HTTPException) as error:
            await routes.process_input(UserInput(text="private-marker"))
        self.assertNotIn("private-marker", str(logs.output))
        self.assertNotIn("private-marker", error.exception.detail)
