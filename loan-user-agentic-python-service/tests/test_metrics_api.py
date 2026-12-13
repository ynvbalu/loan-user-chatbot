"""Offline checks for the read-only metrics endpoint."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.core.models import RequestMetrics
    from src.main import create_app


URL = "/api/v1/metrics/summary"


class MetricsApiTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "metrics #1.sqlite3"
        self.client = self.enterContext(TestClient(create_app(self.path)))

    def record(self, provider="mistral", status=200, **changes):
        values = dict(model_calls=1, reported_calls=1, usage_status="complete",
                      input_tokens=10, output_tokens=5, total_tokens=15, cost_status="estimated",
                      estimated_cost_usd=0.00001, latency_ms=10.0, model_latency_ms=4.0,
                      tool_latency_ms=2.0, tool_calls=1)
        self.client.app.state.metrics.record(
            RequestMetrics(**{**values, **changes}), provider=provider, model="private-model",
            prompt_version="v1", session_id=uuid4(), outcome="ERROR" if status >= 400 else "MESSAGE",
            http_status=status, tool_used=None, replayed=False,
        )

    def test_empty_read_does_not_create_database(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["total_requests"], 0)
        self.assertIsNone(response.json()["average_latency_ms"])
        self.assertFalse(self.path.exists())

    def test_read_only_aggregate_and_provider_filter(self):
        self.record()
        self.record("openai", status=500, latency_ms=20.0)
        before = self.path.read_bytes()
        self.assertEqual(self.client.get(URL).json(), {
            "total_requests": 2, "replayed_requests": 0, "http_errors": 1,
            "model_calls": 2, "tool_calls": 2, "incomplete_usage_requests": 0,
            "missing_cost_requests": 0, "total_tokens": 30, "estimated_cost_usd": 0.00002,
            "average_latency_ms": 15.0, "reported_tokens": 30, "known_cost_usd": 0.00002,
        })
        filtered = self.client.get(URL, params={"provider": "mistral"}).json()
        self.assertEqual(filtered["total_requests"], 1)
        self.assertEqual(filtered["http_errors"], 0)
        self.assertEqual(self.client.get(URL, params={"provider": "unknown"}).status_code, 422)
        self.assertEqual(self.client.post(URL).status_code, 405)
        self.assertEqual(self.path.read_bytes(), before)

    def test_missing_cost_keeps_complete_tokens_and_partial_usage_hides_total(self):
        self.record(cost_status="unpriced_model", estimated_cost_usd=None)
        result = self.client.get(URL).json()
        self.assertEqual(result["total_tokens"], 15)
        self.assertIsNone(result["estimated_cost_usd"])
        self.record(model_calls=2, usage_status="partial", cost_status="incomplete_usage",
                    estimated_cost_usd=None)
        result = self.client.get(URL).json()
        self.assertIsNone(result["total_tokens"])
        self.assertEqual(result["incomplete_usage_requests"], 1)
        self.assertEqual(result["missing_cost_requests"], 2)
        self.assertIsNone(result["estimated_cost_usd"])

    def test_mixed_coverage_preserves_known_usage_without_implying_full_totals(self):
        self.record(status=500, usage_status="unavailable", reported_calls=0,
                    input_tokens=None, output_tokens=None, total_tokens=None,
                    estimated_cost_usd=None, cost_status="incomplete_usage")
        missing = self.client.get(URL).json()
        self.assertIsNone(missing["reported_tokens"])
        self.assertIsNone(missing["known_cost_usd"])
        self.record(cost_status="unsupported_usage", estimated_cost_usd=None)
        self.record(model_calls=2, usage_status="partial", cost_status="incomplete_usage",
                    estimated_cost_usd=None)
        self.record()
        mixed = self.client.get(URL).json()
        self.assertIsNone(mixed["total_tokens"])
        self.assertIsNone(mixed["estimated_cost_usd"])
        self.assertEqual(mixed["reported_tokens"], 45)
        self.assertEqual(mixed["known_cost_usd"], 0.00001)
        self.assertEqual(mixed["incomplete_usage_requests"], 2)
        self.assertEqual(mixed["missing_cost_requests"], 3)

    def test_cached_chat_and_metrics_reads(self):
        payload = {"text": "yes", "session_id": str(uuid4()), "request_id": str(uuid4())}
        for endpoint in ("/api/v1/process", "/api/v1/process/structured"):
            self.assertEqual(self.client.post(endpoint, json=payload).status_code, 200)
        summary = self.client.get(URL).json()
        self.assertEqual(summary["total_requests"], 2)
        self.assertEqual(summary["replayed_requests"], 1)
        self.assertEqual(summary["estimated_cost_usd"], 0)
        self.assertEqual(self.client.get(URL).json(), summary)

    def test_storage_failure_is_redacted(self):
        self.path.write_bytes(b"invalid sqlite file")
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Metrics are unavailable."})
