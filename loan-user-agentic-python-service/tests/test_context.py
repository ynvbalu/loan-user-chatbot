import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.core.context import ContextLimitExceeded, PromptBudget, budget, token_counter
    from src.core.tools import check_user_ooo
    from src.main import create_app


def pair(text):
    return [HumanMessage(content=text), AIMessage(content="answer")]


class ContextTest(unittest.TestCase):
    def test_exact_fit_counts_required_messages_and_tools(self):
        history = pair("first") + pair("second") + pair("third")
        required = [HumanMessage(content="current")]
        counter = PromptBudget(8, lambda _: 1)
        self.assertEqual(counter.select_history([], required, 3), [])
        self.assertEqual(counter.select_history(history, required, 3), history[2:])
        self.assertEqual(counter.select_history(history, required, 4), history[4:])
        self.assertEqual(counter.select_history(history, required, 7), [])
        with self.assertRaises(ContextLimitExceeded):
            counter.select_history(history, required, 8)
        self.assertEqual(len(history), 6)

    def test_never_skips_over_an_oversized_exchange(self):
        counter = PromptBudget(4, lambda text: 10 if "large" in text else 1)
        history = pair("small") + pair("large") + pair("recent")
        self.assertEqual(counter.select_history(history, []), history[-2:])
        self.assertEqual(counter.select_history(history[:-2], []), [])

    def test_multilingual_and_literal_special_tokens(self):
        text = "東京 में ऋण 🏦 <|endoftext|>"
        recent = pair(text)
        cost = sum(map(budget.message_cost, recent))
        self.assertGreater(cost, 0)
        self.assertEqual(PromptBudget(cost, budget.count).select_history(
            pair("old") + recent, []), recent)
        self.assertEqual(token_counter("unknown-test-model")(text), len(text.encode("utf-8")))

    def test_tool_arguments_and_results_are_charged(self):
        call = AIMessage(content="", tool_calls=[{
            "name": "check_user_loans", "args": {"input_str": "ALEX"}, "id": "lookup",
        }])
        result = ToolMessage(content="two loans", tool_call_id="lookup")
        counter = PromptBudget(2, lambda s: 2 if "ALEX" in s else 1)
        with self.assertRaises(ContextLimitExceeded):
            counter.select_history([], [call, result])

    def test_oversized_required_prompt_stops_before_model(self):
        with (
            patch("src.core.agent.budget", PromptBudget(1, len)),
            patch.object(ChatOpenAI, "astream") as stream,
            TestClient(create_app(metrics_path=None)) as client,
        ):
            response = client.post("/api/v1/process", json={"text": "Count users"})
            self.assertEqual(response.status_code, 200)
            self.assertIn("token budget", response.text)
            stream.assert_not_called()

    def test_extraction_is_budgeted_before_model_or_backend(self):
        with (
            patch("src.core.tools.budget", PromptBudget(1, len)),
            patch.object(ChatOpenAI, "invoke") as invoke,
            patch("src.core.backend_client.requests.get") as lookup,
        ):
            with self.assertRaises(ContextLimitExceeded):
                check_user_ooo.invoke({"input_str": "Is Alex available?"})
            invoke.assert_not_called()
            lookup.assert_not_called()

    def test_scratchpad_overflow_stops_without_replaying_tool(self):
        calls = []

        async def stream(model, prompt, *args, **kwargs):
            calls.append(prompt)
            yield AIMessageChunk(content="", tool_calls=[{
                "name": "get_user_count", "id": "count", "args": {},
            }])

        with (
            patch.object(ChatOpenAI, "astream", stream),
            patch("src.core.tools.GetUserCountTool._run",
                  return_value=" abc" * (budget.input_limit + 1)) as lookup,
            TestClient(create_app(metrics_path=None)) as client,
        ):
            response = client.post("/api/v1/process", json={"text": "Count users"})
            self.assertIn("token budget", response.text)
            self.assertEqual(len(calls), 1)
            lookup.assert_called_once()
