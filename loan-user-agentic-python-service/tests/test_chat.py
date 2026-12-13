import os
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_openai import ChatOpenAI

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.main import create_app


class ChatTest(unittest.TestCase):
    def test_streamed_status_question(self):
        question = "Is Alex out of the office?"

        async def stream(model, prompt, *args, **kwargs):
            last = prompt.to_messages()[-1]
            if isinstance(last, ToolMessage):
                self.assertEqual(last.tool_call_id, "call_status")
                self.assertIn("Out of Office", last.content)
                yield AIMessageChunk(content="Alex is out of the office.")
                return
            yield AIMessageChunk(content="", tool_call_chunks=[
                {"id": "call_status", "index": 0, "name": "check_user_ooo", "args": '{"input_str":'}
            ])
            yield AIMessageChunk(content="", tool_call_chunks=[
                {"index": 0, "args": '"Is Alex out of the office?"}'}
            ])

        with (
            patch.object(ChatOpenAI, "astream", stream),
            patch.object(ChatOpenAI, "invoke", return_value=AIMessage(content='{"username":"Alex"}')),
            patch("src.core.backend_client.requests.get") as lookup,
            TestClient(create_app(metrics_path=None)) as client,
        ):
            lookup.return_value.json.return_value = {"oooStatus": True}
            lookup.return_value.status_code = 200
            response = client.post("/api/v1/process", json={"text": question})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.text, "Alex is out of the office.")
            lookup.assert_called_once()
            self.assertTrue(lookup.call_args.args[0].endswith("/api/users/username/alex"))

    def test_blank_output_never_returns_empty_success_or_repeats_a_tool(self):
        with patch("langchain_classic.agents.AgentExecutor.ainvoke") as invoke, TestClient(create_app(metrics_path=None)) as client:
            invoke.return_value = {"output": " ", "intermediate_steps": []}
            response = client.post("/api/v1/process", json={"text": "Hello"})
            self.assertEqual(response.status_code, 502)
            invoke.return_value = {"output": "", "intermediate_steps": [(Mock(tool="check_user_ooo"), "Alex is OOO")]}
            response = client.post("/api/v1/process", json={"text": "Alex OOO?"})
            self.assertEqual(response.text, "Alex is OOO")
            self.assertEqual(invoke.await_count, 2)
