"""Persistence checks use temporary SQLite files and offline model responses."""
import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.api import routes
    from src.core.metrics_store import MetricsStore
    from src.core.models import ChatResponse, UserCountData
    from src.core.token_usage import TokenCallback, UsageTracker
    from src.main import create_app


PLAIN = "/api/v1/process"
STRUCTURED = PLAIN + "/structured"


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "local" / "metrics.sqlite3"
        self.client = self.enterContext(TestClient(create_app(self.path)))

    def rows(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return db.execute("SELECT * FROM request_metrics ORDER BY id").fetchall()

    def test_structured_result_plain_replay_and_conflict(self):
        async def answer(data):
            callback = TokenCallback()
            key = uuid4()
            callback.on_chat_model_start({}, [], run_id=key)
            counts = {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12}
            message = AIMessage(content="private-answer", usage_metadata=counts)
            callback.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]), run_id=key)
            with routes.measure_tool():
                routes.current_turn.get().outcome = ChatResponse(
                    message="private-answer", status="SUCCESS", tool_used="get_user_count",
                    data=UserCountData(user_count=4),
                )
            return {"output": "private-answer"}

        payload = {"text": "private-input", "session_id": str(uuid4()), "request_id": str(uuid4())}
        with patch.object(type(routes.agent_executor), "ainvoke", side_effect=answer) as invoke:
            metadata = self.client.post(STRUCTURED, json=payload).json()["metadata"]
            self.assertEqual(self.client.post(PLAIN, json=payload).text, "private-answer")
            conflict = self.client.post(PLAIN, json={**payload, "text": "different"})
            self.assertEqual(conflict.status_code, 409)
            invoke.assert_awaited_once()

        first, replay, error = self.rows()
        self.assertEqual({key: first[key] for key in metadata}, metadata)
        self.assertEqual(first["provider"], routes.LLM_PROVIDER.value)
        self.assertEqual(first["model"], routes.LLM_MODEL)
        self.assertEqual(first["prompt_version"], routes.PROMPT_VERSION)
        self.assertTrue(first["recorded_at_utc"].endswith("Z"))
        self.assertEqual(first["tool_used"], "get_user_count")
        self.assertEqual(first["tool_calls"], 1)
        self.assertEqual(first["total_tokens"], 12)
        self.assertGreater(first["estimated_cost_usd"], 0)
        self.assertEqual(first["replayed"], 0)
        self.assertEqual(replay["replayed"], 1)
        self.assertEqual(replay["session_hash"], first["session_hash"])
        self.assertEqual(replay["estimated_cost_usd"], 0)
        self.assertEqual(replay["tool_calls"], 0)
        self.assertIsNone(replay["tool_used"])
        self.assertEqual((error["outcome"], error["http_status"]), ("ERROR", 409))
        for value in (*payload.values(), "private-answer"):
            self.assertNotIn(value.encode(), self.path.read_bytes())

    def test_reopening_after_reset_preserves_history_and_separates_sessions(self):
        session = str(uuid4())
        self.client.post(PLAIN, json={"text": "yes", "session_id": session})
        self.client.delete("/api/v1/sessions/" + session)
        with TestClient(create_app(self.path)) as restarted:
            restarted.post(PLAIN, json={"text": "yes", "session_id": str(uuid4())})
            restarted.post(PLAIN, json={"text": "yes"})
        first, second, legacy = self.rows()
        self.assertEqual(len(first["session_hash"]), 64)
        self.assertNotEqual(first["session_hash"], second["session_hash"])
        self.assertIsNone(legacy["session_hash"])

    def test_validation_and_health_skip_storage(self):
        self.client.get("/health")
        self.assertEqual(self.client.post(PLAIN, json={}).status_code, 422)
        self.assertFalse(self.path.exists())

    def test_failed_model_has_unknown_cost_and_no_error_details(self):
        async def fail(data):
            TokenCallback().on_chat_model_start({}, [], run_id=uuid4())
            raise RuntimeError("private-error")

        with patch.object(type(routes.agent_executor), "ainvoke", side_effect=fail):
            self.assertEqual(self.client.post(PLAIN, json={"text": "hello"}).status_code, 500)
        row, = self.rows()
        self.assertEqual((row["outcome"], row["http_status"]), ("ERROR", 500))
        self.assertEqual(row["usage_status"], "unavailable")
        self.assertIsNone(row["total_tokens"])
        self.assertIsNone(row["estimated_cost_usd"])
        self.assertNotIn(b"private-error", self.path.read_bytes())

    def test_locked_database_preserves_reply_and_recovers_without_repeating_work(self):
        self.path.parent.mkdir()
        payload = {"text": "hello", "session_id": str(uuid4()), "request_id": str(uuid4())}
        with patch.object(type(routes.agent_executor), "ainvoke", return_value={"output": "ok"}) as invoke:
            finished = Event()
            store = self.client.app.state.metrics
            record = store.record

            def write(*args, **kwargs):
                try:
                    return record(*args, **kwargs)
                finally:
                    finished.set()

            with closing(sqlite3.connect(self.path)) as db, patch.object(store, "record", write):
                db.execute("BEGIN EXCLUSIVE")
                with self.assertLogs(routes.logger, "WARNING") as logs:
                    self.assertEqual(self.client.post(PLAIN, json=payload).text, "ok")
                # The HTTP timeout can return before the SQLite thread exits.
                # Keep the exclusive lock until that worker has actually stopped.
                self.assertTrue(finished.wait(5))
                self.assertNotIn(str(self.path), str(logs.output))
            self.assertEqual(self.client.post(PLAIN, json=payload).text, "ok")
            invoke.assert_awaited_once()
        row, = self.rows()
        self.assertEqual(row["replayed"], 1)

    def test_concurrent_records_are_distinct(self):
        store = MetricsStore(self.path)

        def save(_):
            store.record(UsageTracker().snapshot(), provider="mock", model="mock", prompt_version="v1",
                         session_id=None, outcome="MESSAGE", http_status=200, tool_used=None, replayed=False)

        with ThreadPoolExecutor(max_workers=8) as workers:
            list(workers.map(save, range(24)))
        self.assertEqual(len({row["id"] for row in self.rows()}), 24)
