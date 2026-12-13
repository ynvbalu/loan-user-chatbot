"""Deterministic timing checks without real sleeps or provider calls."""
import asyncio
import os
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.outputs import LLMResult

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.core import backend_client, memory
    from src.core.token_usage import TokenCallback, measure_tool, track_usage
    from src.main import create_app


class LatencyTest(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch("src.core.token_usage.perf_counter_ns", return_value=0))
        self.callback = TokenCallback()

    def advance(self, ms):
        self.clock.return_value += int(ms * 1_000_000)

    def test_nested_extraction_does_not_inflate_wall_time(self):
        first, extraction = uuid4(), uuid4()
        with track_usage() as tracker:
            self.advance(2)
            tracker.start(first)
            self.advance(10)
            tracker.report(first, {"input_tokens": 3, "output_tokens": 1, "total_tokens": 4})
            with measure_tool():
                tracker.start(extraction)
                self.advance(6)
                tracker.report(extraction, None)
                self.advance(4.125)
            self.advance(1)
            metrics = tracker.snapshot()
        self.assertEqual(metrics.latency_ms, 23.125)
        self.assertEqual(metrics.model_latency_ms, 16)
        self.assertEqual(metrics.tool_latency_ms, 10.125)
        self.assertEqual(metrics.tool_calls, 1)
        self.assertEqual(metrics.usage_status, "partial")
        self.assertEqual(metrics.total_tokens, 4)

    def test_error_and_duplicate_callbacks_stop_timing_once(self):
        run = uuid4()
        with track_usage() as tracker:
            self.callback.on_chat_model_start({}, [], run_id=run)
            self.advance(2)
            self.callback.on_chat_model_start({}, [], run_id=run)
            self.advance(1)
            self.callback.on_llm_error(ValueError(), run_id=run)
            self.advance(4)
            self.callback.on_llm_end(LLMResult(generations=[]), run_id=run)
            with self.assertRaises(RuntimeError), measure_tool():
                self.advance(8)
                raise RuntimeError()
            self.advance(1)
            metrics = tracker.snapshot()
        self.assertEqual(metrics.model_latency_ms, 3)
        self.assertEqual(metrics.tool_latency_ms, 8)
        self.assertEqual(metrics.latency_ms, 16)
        self.assertEqual(metrics.usage_status, "unavailable")

    def test_in_flight_calls_stop_at_request_snapshot(self):
        run = uuid4()
        with track_usage() as tracker:
            with measure_tool():
                self.advance(5)
                tracker.start(run)
                self.advance(10)
                timed_out = tracker.snapshot()
                self.advance(100)
                tracker.report(run, None)
        self.assertEqual(timed_out.latency_ms, 15)
        self.assertEqual(timed_out.model_latency_ms, 10)
        self.assertEqual(timed_out.tool_latency_ms, 15)

    def test_concurrent_threads_keep_request_timings_separate(self):
        def work():
            with measure_tool():
                return True

        async def request(count):
            with track_usage() as tracker:
                for _ in range(count):
                    await asyncio.to_thread(work)
                return tracker.snapshot().tool_calls

        async def exercise():
            return await asyncio.gather(request(1), request(3))

        self.assertEqual(asyncio.run(exercise()), [1, 3])

    def test_confirmation_and_replay_have_independent_metrics(self):
        session = uuid4()
        memory.conversation(session).pending = memory.Transfer("alex", "linda")
        body = {"text": "Yes", "session_id": str(session), "request_id": str(uuid4())}

        def transfer(*args, **kwargs):
            self.advance(21)
            return Mock(status_code=200)

        with patch.object(backend_client, "requests") as http, TestClient(create_app(metrics_path=None)) as client:
            http.get.side_effect = [
                Mock(status_code=200, **{"json.return_value": True}),
                Mock(status_code=200, **{"json.return_value": {"hasLoans": True, "loanCount": 1}}),
            ]
            http.post.side_effect = transfer
            first = client.post("/api/v1/process/structured", json=body).json()
            self.assertEqual(first["status"], "SUCCESS")
            self.assertEqual(first["metadata"]["tool_calls"], 1)
            self.assertEqual(first["metadata"]["tool_latency_ms"], 21)
            self.assertEqual(first["metadata"]["model_latency_ms"], 0)
            replay = client.post("/api/v1/process", json=body)
            self.assertEqual(float(replay.headers["x-ai-tool-latency-ms"]), 0)
            self.assertEqual(int(replay.headers["x-ai-tool-calls"]), 0)
            self.assertEqual(float(replay.headers["x-ai-latency-ms"]), 0)
            http.post.assert_called_once()
            client.delete(f"/api/v1/sessions/{session}")
