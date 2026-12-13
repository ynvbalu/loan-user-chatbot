"""Deterministic standard text estimates with synthetic token counts."""
import os
import unittest
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.api import routes
    from src.config.pricing import RATES
    from src.config.provider import Provider
    from src.core.token_usage import TokenCallback, UsageTracker
    from src.main import create_app


def usage(inputs, outputs, **details):
    return {"input_tokens": inputs, "output_tokens": outputs,
            "total_tokens": inputs + outputs, **details}


def record(tracker, counts):
    key = uuid4()
    tracker.start(key)
    tracker.report(key, counts)
    return key


class CostTest(unittest.TestCase):
    def setUp(self):
        self.mistral = RATES[Provider.MISTRAL, Provider.MISTRAL.default_model]
        self.openai = RATES[Provider.OPENAI, Provider.OPENAI.default_model]

    def test_mistral_small_and_tiny_amounts(self):
        self.assertEqual(self.mistral.estimate(usage(1_000_000, 1_000_000)), Decimal("0.75"))
        self.assertEqual(self.mistral.estimate(usage(1, 0)), Decimal("0.00000015"))
        self.assertEqual(self.mistral.estimate(usage(0, 1)), Decimal("0.00000060"))

    def test_mistral_cache_read_pricing(self):
        tracker = UsageTracker(self.mistral)
        record(tracker, usage(1000, 10, input_token_details={"cache_read": 800}))
        result = tracker.snapshot()
        self.assertEqual(result.total_tokens, 1010)
        self.assertEqual(result.estimated_cost_usd, 0.000048)
        self.assertEqual(result.cost_status, "estimated")
        for details in ({"cache_read": 1001}, {"cache_creation": 1}):
            self.assertIsNone(self.mistral.estimate(usage(1000, 10, input_token_details=details)))

    def test_cache_reads_and_writes_are_subsets_of_input(self):
        counts = usage(100, 10, input_token_details={"cache_read": 40, "cache_creation": 10},
                       output_token_details={"reasoning": 5})
        # 50 regular inputs, 40 cached, 10 cache writes and 10 outputs.
        self.assertEqual(self.openai.estimate(counts), Decimal("0.000253"))

    def test_long_context_threshold_applies_per_call(self):
        self.assertEqual(self.openai.estimate(usage(272_000, 1)), Decimal("0.544012"))
        self.assertEqual(self.openai.estimate(usage(272_001, 1)), Decimal("1.088022"))
        tracker = UsageTracker(self.openai)
        for _ in range(2):
            record(tracker, usage(150_000, 1))
        self.assertEqual(tracker.snapshot().estimated_cost_usd, 0.600024)

    def test_three_calls_and_duplicate_callback(self):
        tracker = UsageTracker(self.mistral)
        for counts in (usage(20, 5), usage(7, 3), usage(20, 5)):
            key = record(tracker, counts)
            tracker.report(key, counts)
        result = tracker.snapshot()
        self.assertEqual(result.cost_status, "estimated")
        self.assertEqual(result.estimated_cost_usd, 0.00001485)

    def test_incomplete_call_does_not_report_a_subtotal(self):
        tracker = UsageTracker(self.mistral)
        record(tracker, usage(24, 8))
        tracker.start(uuid4())
        result = tracker.snapshot()
        self.assertEqual(result.total_tokens, 32)
        self.assertEqual(result.cost_status, "incomplete_usage")
        self.assertIsNone(result.estimated_cost_usd)

    def test_unsupported_usage_keeps_token_totals(self):
        for details in ({"cache_read": 11}, {"cache_creation": -1}, {"cache_read": True},
                        {"priority": 1}, {"flex": 1}, {"audio": 1}, None):
            with self.subTest(details=details):
                tracker = UsageTracker(self.openai)
                record(tracker, usage(10, 1, input_token_details=details))
                result = tracker.snapshot()
                self.assertEqual(result.total_tokens, 11)
                self.assertEqual(result.cost_status, "unsupported_usage")
                self.assertIsNone(result.estimated_cost_usd)

    def test_unpriced_model_and_no_calls_are_distinct(self):
        tracker = UsageTracker(RATES.get((Provider.MISTRAL, "unknown-model")))
        self.assertEqual(tracker.snapshot().estimated_cost_usd, 0)
        self.assertEqual(tracker.snapshot().cost_status, "no_calls")
        record(tracker, usage(12, 1))
        self.assertEqual(tracker.snapshot().cost_status, "unpriced_model")
        self.assertIsNone(tracker.snapshot().estimated_cost_usd)

    def test_plain_headers_and_json_replay(self):
        from langchain_core.messages import AIMessage
        from langchain_core.outputs import ChatGeneration, LLMResult

        async def answer(data):
            callback = TokenCallback()
            key = uuid4()
            callback.on_chat_model_start({}, [], run_id=key)
            message = AIMessage(content="Hello", usage_metadata=usage(10, 2))
            result = LLMResult(generations=[[ChatGeneration(message=message)]])
            callback.on_llm_end(result, run_id=key)
            return {"output": "Hello"}

        with (
            TestClient(create_app(metrics_path=None)) as client,
            patch.object(routes, "LLM_PROVIDER", Provider.MISTRAL),
            patch.object(routes, "LLM_MODEL", Provider.MISTRAL.default_model),
            patch.object(type(routes.agent_executor), "ainvoke", side_effect=answer) as invoke,
        ):
            payload = {"text": "Hello", "request_id": str(uuid4())}
            first = client.post("/api/v1/process", json=payload)
            self.assertEqual(first.text, "Hello")
            self.assertEqual(first.headers["x-ai-cost-status"], "estimated")
            self.assertEqual(Decimal(first.headers["x-ai-estimated-cost-usd"]), Decimal("0.0000027"))
            second = client.post("/api/v1/process/structured", json=payload).json()
            self.assertEqual(second["metadata"]["estimated_cost_usd"], 0)
            invoke.assert_awaited_once()
            with patch.object(routes, "LLM_MODEL", "unpriced"):
                unknown = client.post("/api/v1/process", json={"text": "Hello"})
                self.assertEqual(unknown.headers["x-ai-cost-status"], "unpriced_model")
                self.assertNotIn("x-ai-estimated-cost-usd", unknown.headers)
