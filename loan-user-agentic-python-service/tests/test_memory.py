import os
import unittest
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_openai import ChatOpenAI

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.main import app
    from src.core import memory
    from src.core.context import budget


class ConversationTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(memory._sessions, clear=True))
        self.client = self.enterContext(TestClient(app))
        self.session = str(uuid4())

    def send(self, text, session=None):
        response = self.client.post("/api/v1/process", json={
            "text": text, "session_id": session or self.session,
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.text

    def test_history_window_isolation_reset_and_legacy_requests(self):
        with patch("langchain_classic.agents.AgentExecutor.ainvoke") as invoke:
            invoke.return_value = {"output": "answer"}
            for number in range(12):
                self.send(str(number))
            messages = invoke.call_args.args[0]["chat_history"]
            self.assertEqual(len(messages), 20)
            self.assertEqual([m.content for m in messages[::2]], [str(n) for n in range(1, 11)])
            self.send("another tab", str(uuid4()))
            self.assertEqual(invoke.call_args.args[0]["chat_history"], [])
            for _ in range(2):
                self.client.post("/api/v1/process", json={"text": "no session"})
                self.assertEqual(invoke.call_args.args[0]["chat_history"], [])
            reset = self.client.delete("/api/v1/sessions/" + self.session)
            self.assertEqual(reset.status_code, 204)
            self.send("new chat")
            self.assertEqual(invoke.call_args.args[0]["chat_history"], [])

    def test_trimming_preserves_pending_transfer_and_original_expiry(self):
        chat = memory.conversation(UUID(self.session))
        chat.remember("earlier question", " abc" * (budget.input_limit + 1))
        chat.pending = memory.Transfer("alex", "linda", created=100)
        proposal = chat.pending
        self.assertEqual(budget.select_history(chat.history.messages, []), [])
        self.assertIs(chat.pending, proposal)
        self.assertEqual(len(chat.history.messages), 2)
        with (
            patch("src.api.routes.monotonic", return_value=100 + memory.CONFIRM_SECONDS - 1),
            patch("src.api.routes.execute_transfer", return_value="done") as execute,
        ):
            self.assertEqual(self.send("Yes"), "done")
            execute.assert_called_once_with("alex", "linda")

    def test_agent_receives_only_the_recent_pairs_that_fit(self):
        chat = memory.conversation(UUID(self.session))
        chat.remember("old", " abc" * (budget.input_limit + 1))
        chat.remember("Is Alex available?", "Alex is OOO.")
        seen = []

        async def stream(model, prompt, *args, **kwargs):
            seen.extend(m.content for m in prompt.to_messages()[1:])
            yield AIMessageChunk(content="Two loans.")

        with patch.object(ChatOpenAI, "astream", stream):
            self.send("How many loans does he have?")
        self.assertEqual(seen, [
            "Is Alex available?", "Alex is OOO.", "How many loans does he have?",
        ])
        self.assertEqual(len(chat.history.messages), 6)

    def test_follow_up_reaches_tool_with_resolved_name(self):
        async def stream(model, prompt, *args, **kwargs):
            messages = prompt.to_messages()
            if isinstance(messages[-1], ToolMessage):
                yield AIMessageChunk(content=messages[-1].content)
            elif messages[-1].content == "Is Alex out of office?":
                yield AIMessageChunk(content="Alex is out of office.")
            else:
                self.assertEqual([m.content for m in messages[1:]], [
                    "Is Alex out of office?", "Alex is out of office.", "How many loans does he have?",
                ])
                yield AIMessageChunk(content="", tool_calls=[{
                    "name": "check_user_loans", "id": "loans",
                    "args": {"input_str": "How many loans does Alex have?"},
                }])

        with (
            patch.object(ChatOpenAI, "astream", stream),
            patch.object(ChatOpenAI, "invoke", return_value=AIMessage(content='{"username":"Alex"}')),
            patch("src.core.tools.requests.get") as lookup,
        ):
            lookup.return_value.json.return_value = {"hasLoans": True, "loanCount": 2}
            self.send("Is Alex out of office?")
            self.assertIn("2 loan", self.send("How many loans does he have?"))
            self.assertTrue(lookup.call_args.args[0].endswith("/alex/has-loans"))

    def test_only_the_next_message_can_confirm_inferred_names(self):
        async def stream(model, prompt, *args, **kwargs):
            yield AIMessageChunk(content="", tool_calls=[{
                "name": "transfer_loan", "id": "transfer",
                "args": {"input_str": "Transfer loans from Alex to Linda"},
            }])

        with (
            patch.object(ChatOpenAI, "astream", stream),
            patch.object(ChatOpenAI, "invoke", return_value=AIMessage(
                content='{"fromUsername":"Alex","toUsername":"Linda"}')),
            patch("src.core.tools.requests") as http,
        ):
            question = "Transfer his loans to Linda"
            self.assertIn("alex to linda", self.send(question))
            self.assertIn("no pending", self.send("Yes", str(uuid4())))
            self.assertIn("cancelled", self.send("No"))
            self.assertIn("no pending", self.send("Yes"))
            self.send(question)
            self.client.delete("/api/v1/sessions/" + self.session)
            self.assertIn("no pending", self.send("Confirm"))
            self.send(question)
            with patch("src.api.routes.CONFIRM_SECONDS", 0):
                self.assertIn("no pending", self.send("Yes"))
            self.send(question)
            http.get.return_value.json.return_value = False
            self.assertIn("Cannot transfer", self.send("Yes"))
            self.send(question)
            http.post.assert_not_called()
            http.get.side_effect = [Mock(**{"json.return_value": True}),
                                    Mock(**{"json.return_value": {"hasLoans": True}})]
            http.post.return_value.status_code = 200
            self.assertIn("Successfully transferred", self.send("Yes"))
            self.assertIn("no pending", self.send("Yes"))
            http.post.assert_called_once()
            self.assertEqual(http.post.call_args.kwargs["json"], {
                "fromUsername": "alex", "toUsername": "linda", "requireSourceOoo": True,
            })
