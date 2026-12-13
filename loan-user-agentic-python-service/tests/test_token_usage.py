"""Offline accounting tests. No request, model or session content belongs in usage logs."""
import asyncio
import json
import os
import unittest
from unittest.mock import ANY, patch
from uuid import uuid4

from fastapi.testclient import TestClient
import httpx2 as httpx

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.api import routes
    from src.config.settings import LLM_PROVIDER
    from src.core.token_usage import UsageTracker, TokenCallback, track_usage
    from src.main import create_app


ENDPOINT = "/api/v1/process"
COUNTS = {"input_tokens": 11, "output_tokens": 3, "total_tokens": 14}


class UsageTest(unittest.TestCase):
    def test_missing_and_invalid_reports_are_unknown(self):
        tracker = UsageTracker()
        for value in (None, {}, {**COUNTS, "total_tokens": 18}, {**COUNTS, "input_tokens": True},
                      {**COUNTS, "output_tokens": -1}, {**COUNTS, "input_tokens": "11"}):
            run = uuid4()
            tracker.start(run)
            tracker.report(run, value)
        snapshot = tracker.snapshot()
        self.assertEqual(snapshot.usage_status, "unavailable")
        self.assertEqual(snapshot.reported_calls, 0)
        self.assertIsNone(snapshot.input_tokens)
        self.assertIsNone(snapshot.output_tokens)
        self.assertIsNone(snapshot.total_tokens)

    def test_partial_report_and_duplicate_notifications(self):
        tracker = UsageTracker()
        first, second = uuid4(), uuid4()
        for run in (first, second, first):
            tracker.start(run)
        tracker.report(first, COUNTS)
        tracker.report(first, COUNTS)
        tracker.report(uuid4(), COUNTS)
        partial = tracker.snapshot()
        self.assertEqual(partial.model_dump(), {
            "estimated_cost_usd": None, "cost_status": "incomplete_usage",
            "latency_ms": ANY, "tool_latency_ms": 0, "model_latency_ms": ANY, "tool_calls": 0,
            **COUNTS, "usage_status": "partial", "model_calls": 2, "reported_calls": 1,
        })
        tracker.report(second, COUNTS)
        self.assertEqual(tracker.snapshot().total_tokens, 28)
        self.assertEqual(partial.total_tokens, 14)

    def test_concurrent_requests_and_worker_threads_are_isolated(self):
        callback = TokenCallback()

        async def run(count):
            with track_usage() as tracker:
                for _ in range(count):
                    await asyncio.to_thread(callback.on_chat_model_start, {}, [], run_id=uuid4())
                return tracker.snapshot().model_calls

        async def exercise():
            with track_usage() as outer:
                self.assertEqual(await asyncio.gather(run(2), run(5)), [2, 5])
                self.assertEqual(outer.snapshot().model_calls, 0)

        asyncio.run(exercise())


class TokenApiTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app(metrics_path=None)))
        self.stream = self.enterContext(patch.object(httpx.AsyncHTTPTransport, "handle_async_request"))
        self.extract = self.enterContext(patch.object(httpx.HTTPTransport, "handle_request"))
        self.lookup = self.enterContext(patch("src.core.backend_client.requests.get"))
        self.lookup.return_value.status_code = 200
        self.lookup.return_value.json.return_value = {"hasLoans": True, "loanCount": 2}

    def stream_reply(self, *, tool=False, usage=True):
        delta = {"role": "assistant", "content": "Hello"}
        if tool:
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0, "id": "test", "type": "function",
                "function": {"name": "check_user_loans", "arguments": json.dumps({"input_str": "Alex"})},
            }]}
        chunks = [{"choices": [{"index": 0, "delta": delta, "finish_reason": "tool_calls" if tool else "stop"}]}]
        if usage:
            counts = {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14}
            if LLM_PROVIDER.value == "mistral":
                chunks[0]["usage"] = counts
            else:
                chunks.append({"choices": [], "usage": counts})
        body = "".join("data: " + json.dumps(chunk) + "\n\n" for chunk in chunks)
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"},
                              content=body + "data: [DONE]\n\n")

    def test_partial_usage_includes_extraction_and_never_estimates(self):
        self.stream.side_effect = [self.stream_reply(tool=True, usage=False), self.stream_reply()]
        self.extract.return_value = httpx.Response(200, json={
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": '{"username":"alex"}'}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 2, "total_tokens": 9},
        })
        result = self.client.post(ENDPOINT + "/structured", json={"text": "How many loans for Alex?"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["metadata"], {
            "estimated_cost_usd": None, "cost_status": "incomplete_usage",
            "latency_ms": ANY, "tool_latency_ms": ANY, "model_latency_ms": ANY, "tool_calls": 1,
            "usage_status": "partial", "model_calls": 3, "reported_calls": 2,
            "input_tokens": 18, "output_tokens": 5, "total_tokens": 23,
        })
        self.extract.assert_called_once()
        self.assertEqual(self.stream.call_count, 2)

    def test_plain_text_headers_and_cross_format_replay(self):
        self.stream.return_value = self.stream_reply()
        payload = {"text": "private-marker", "request_id": str(uuid4())}
        with self.assertLogs(routes.logger, level="INFO") as logs:
            first = self.client.post(ENDPOINT, json=payload)
            replay = self.client.post(ENDPOINT + "/structured", json=payload)
        self.assertEqual(first.text, "Hello")
        self.assertEqual(first.headers["x-ai-usage-status"], "complete")
        self.assertEqual(first.headers["x-ai-total-tokens"], "14")
        self.assertEqual(replay.json()["metadata"], {
            "estimated_cost_usd": 0.0, "cost_status": "no_calls",
            "latency_ms": ANY, "tool_latency_ms": 0, "model_latency_ms": 0, "tool_calls": 0,
            "usage_status": "no_calls", "model_calls": 0, "reported_calls": 0,
            "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
        })
        self.stream.assert_awaited_once()
        for marker in ("private-marker", payload["request_id"], "Hello"):
            self.assertNotIn(marker, str(logs.output))

    def test_provider_omits_usage(self):
        self.stream.return_value = self.stream_reply(usage=False)
        response = self.client.post(ENDPOINT + "/structured", json={"text": "Hello"})
        usage = response.json()["metadata"]
        self.assertEqual(usage["usage_status"], "unavailable")
        self.assertEqual(usage["model_calls"], 1)
        self.assertIsNone(usage["total_tokens"])

    def test_no_model_invocation(self):
        response = self.client.post(ENDPOINT + "/structured", json={"text": "Yes"})
        self.assertEqual(response.json()["metadata"]["usage_status"], "no_calls")
        self.stream.assert_not_awaited()

    def test_rejected_key_returns_safe_provider_guidance(self):
        for extraction in (False, True):
            with self.subTest(extraction=extraction):
                rejected = httpx.Response(401, json={"error": {"message": "private-marker"}})
                self.stream.return_value = self.stream_reply(tool=True) if extraction else rejected
                self.extract.return_value = rejected
                with self.assertLogs(routes.logger, level="INFO") as logs:
                    response = self.client.post(ENDPOINT + "/structured", json={"text": "Does Alex have loans?"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["status"], "ERROR")
                self.assertIn(LLM_PROVIDER.key_name, response.json()["message"])
                self.assertNotIn("private-marker", response.text + str(logs.output))
        self.lookup.assert_not_called()

    def test_model_failure_logs_missing_usage_without_leaking_content(self):
        self.stream.side_effect = RuntimeError("private-marker")
        with self.assertLogs(routes.logger, level="INFO") as logs:
            response = self.client.post(ENDPOINT, json={"text": "private-marker"})
        self.assertEqual(response.status_code, 500)
        self.assertIn('"usage_status":"unavailable"', str(logs.output))
        self.assertNotIn("private-marker", str(logs.output))
