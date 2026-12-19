import asyncio
import importlib.util
import json
import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

import httpx2 as httpx

from src.config.provider import Provider
from src.core.llm_factory import create_llm

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.core import agent, tools
    from src.core.context import token_counter


class ProviderTest(unittest.TestCase):
    def test_provider_selection_and_missing_credentials(self):
        self.assertIs(Provider.parse(" Mistral "), Provider.MISTRAL)
        with self.assertRaisesRegex(ValueError, "LLM_PROVIDER"):
            Provider.parse("typo")
        with self.assertRaisesRegex(ValueError, "MISTRAL_API_KEY"):
            create_llm(Provider.MISTRAL, "mistral-small-latest", "", 256)

    def test_openai_defaults(self):
        provider = Provider.OPENAI
        client = create_llm(provider, provider.default_model, "offline-test", 512)
        self.assertEqual(client.model_name, "gpt-5.6-terra")
        self.assertEqual(client.reasoning_effort, "none")
        self.assertEqual(client.max_tokens, 512)

    def test_mistral_count_is_independent_of_openai_tokenizer(self):
        with patch("tiktoken.encoding_for_model") as tokenizer:
            count = token_counter("mistral-small-latest", Provider.MISTRAL)
            self.assertEqual(count("東京"), 6)
            tokenizer.assert_not_called()

    def load_launcher(self):
        path = Path(__file__).resolve().parents[2] / "launch.py"
        spec = importlib.util.spec_from_file_location("launch", path)
        launcher = importlib.util.module_from_spec(spec)
        with patch("sys.path", list(sys.path)):
            spec.loader.exec_module(launcher)
        return launcher

    def test_backend_command_uses_platform_maven_and_loopback(self):
        launcher = self.load_launcher()
        for platform, executable in (("darwin", "mvn"), ("win32", "mvn.cmd")):
            with self.subTest(platform=platform), patch.object(sys, "platform", platform), \
                    patch.object(launcher.shutil, "which", return_value=executable) as which:
                folder, args = launcher.command("Backend", {"JAVA_HOME": "jdk-21"})
                which.assert_called_once_with(executable)
                self.assertEqual(folder, launcher.BACK)
                self.assertEqual(args, [executable, "spring-boot:run",
                                        "-Dspring-boot.run.arguments=--server.address=127.0.0.1"])

    def test_launcher_uses_only_the_selected_key(self):
        launcher = self.load_launcher()
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "openai-test"}, clear=True),
            patch("dotenv.dotenv_values", return_value={"LLM_PROVIDER": "mistral"}),
            patch("getpass.getpass", return_value="mistral-test") as prompt,
        ):
            self.assertEqual(launcher.chatbot_credentials(None), {
                "LLM_PROVIDER": "mistral", "MISTRAL_API_KEY": "mistral-test",
            })
            prompt.assert_called_once()
            self.assertEqual(launcher.chatbot_credentials("openai"), {
                "LLM_PROVIDER": "openai", "OPENAI_API_KEY": "openai-test",
            })

    def test_missing_status_never_changes_availability(self):
        with patch.object(tools, "llm") as model, patch.object(tools.backend.requests, "put") as put:
            model.invoke.return_value.content = '{"username":"alex"}'
            tools.set_user_ooo.invoke({"input_str": "Change status for Alex"})
            put.assert_not_called()

    def test_mistral_stream_tool_extraction_and_followup(self):
        client = create_llm(Provider.MISTRAL, "mistral-small-latest", "offline-test", 512)
        calls = []

        def respond(request):
            self.assertEqual(str(request.url), "https://api.mistral.ai/v1/chat/completions")
            body = json.loads(request.content)
            calls.append(body)
            self.assertEqual(body["model"], "mistral-small-latest")
            self.assertEqual(body["max_tokens"], 512)
            self.assertNotIn("max_completion_tokens", body)
            self.assertNotIn("reasoning_effort", body)
            if not body.get("stream"):
                self.assertEqual(body["response_format"], {"type": "json_object"})
                return httpx.Response(200, json={"choices": [{"index": 0, "finish_reason": "stop",
                    "message": {"role": "assistant", "content": '{"username":"Alex"}'}}]})
            self.assertFalse(body["parallel_tool_calls"])
            self.assertEqual({tool["function"]["name"] for tool in body["tools"]},
                             {"get_user_count", "check_user_loans"})
            if body["messages"][-1]["role"] == "tool":
                self.assertEqual(body["messages"][-1]["tool_call_id"], "abc123xyz")
                delta = {"role": "assistant", "content": "Alex has two loans."}
                finish = "stop"
            else:
                delta = {"role": "assistant", "tool_calls": [{
                    "index": 0, "id": "abc123xyz", "type": "function",
                    "function": {"name": "check_user_loans", "arguments": '{"input_str":"Alex"}'},
                }]}
                finish = "tool_calls"
            chunk = {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"},
                                  content="data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n")

        with (
            patch.object(agent, "llm", client),
            patch.object(tools, "llm", client),
            patch.object(tools, "LLM_PROVIDER", Provider.MISTRAL),
            patch.object(httpx.HTTPTransport, "handle_request", side_effect=respond),
            patch.object(httpx.AsyncHTTPTransport, "handle_async_request", side_effect=respond),
            patch.object(tools.backend.requests, "get") as lookup,
        ):
            lookup.return_value.status_code = 200
            lookup.return_value.json.return_value = {"hasLoans": True, "loanCount": 2}
            result = asyncio.run(agent.create_agent().ainvoke({"input": "How many loans for Alex?"}))
            self.assertEqual(result["output"], "Alex has two loans.")
            self.assertEqual(len(calls), 3)
            lookup.assert_called_once()
