import asyncio
import os
import unittest
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_openai import ChatOpenAI

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.main import create_app
    from src.core import memory
    from src.core.context import budget
    from src.api import routes
    from src.core.models import UserInput


class ConversationTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(memory._sessions, clear=True))
        self.client = self.enterContext(TestClient(create_app(metrics_path=None)))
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
            patch("src.core.backend_client.requests.get") as lookup,
        ):
            lookup.return_value.status_code = 200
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
            patch("src.core.backend_client.requests") as http,
        ):
            # Each proposal below must stand alone, including after New Chat.
            question = "Transfer Alex's loans to Linda"
            self.assertIn("alex to linda", self.send(question))
            self.assertIn("no pending", self.send("Yes", str(uuid4())))
            self.assertIn("cancelled", self.send("No"))
            self.assertIn("no pending", self.send("Yes"))
            self.send(question)
            self.send("No")
            self.assertIn("source and destination", self.send("Transfer his loans to Linda"))
            self.assertIn("no pending", self.send("Yes"))
            self.send(question)
            self.client.delete("/api/v1/sessions/" + self.session)
            self.assertIn("no pending", self.send("Confirm"))
            self.send(question)
            with patch("src.api.routes.CONFIRM_SECONDS", 0):
                self.assertIn("no pending", self.send("Yes"))
            self.send(question)
            http.get.return_value.status_code = 200
            http.get.return_value.json.return_value = False
            self.assertIn("Cannot transfer", self.send("Yes"))
            self.send(question)
            http.post.assert_not_called()
            http.get.side_effect = [Mock(status_code=200, **{"json.return_value": True}),
                                    Mock(status_code=200, **{"json.return_value": {"hasLoans": True, "loanCount": 2}})]
            http.post.return_value.status_code = 200
            self.assertIn("Successfully transferred", self.send("Yes"))
            self.assertIn("no pending", self.send("Yes"))
            http.post.assert_called_once()
            self.assertEqual(http.post.call_args.kwargs["json"], {
                "fromUsername": "alex", "toUsername": "linda", "requireSourceOoo": True,
            })

    def test_reference_is_budgeted_even_when_the_question_is_trimmed(self):
        chat = memory.conversation(UUID(self.session))
        chat.business = memory.BusinessContext("alex")
        chat.remember("Is Alex available?", " abc" * (budget.input_limit + 1))
        prompts = []

        async def stream(model, prompt, *args, **kwargs):
            prompts.append(prompt.to_messages())
            yield AIMessageChunk(content="Which loan?")

        with patch.object(ChatOpenAI, "astream", stream):
            self.send("What about his loans?")
            self.send("What about his loans?", str(uuid4()))
        self.assertEqual(len(prompts[0]), 2)
        self.assertIn("Last verified username: alex.", prompts[0][0].content)
        self.assertNotIn("Last verified username:", prompts[1][0].content)


class SessionLifecycleTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(memory._sessions, clear=True))
        self.session = uuid4()

    async def send(self, text, session=None):
        return await routes.process_input(UserInput(text=text, session_id=session or self.session))

    async def test_interleaved_sessions_and_serialized_turns(self):
        started, release = asyncio.Event(), asyncio.Event()
        seen = []

        async def invoke(data):
            turn = memory.current_turn.get()
            seen.append((turn.text, data["reference_username"]))
            if turn.text == "Alex":
                turn.observe("alex")
                started.set()
                await release.wait()
            if turn.text == "Linda":
                turn.observe("linda")
            self.assertIs(turn, memory.current_turn.get())
            return {"output": "done"}

        other = uuid4()
        with patch.object(type(routes.agent_executor), "ainvoke", side_effect=invoke):
            first = asyncio.create_task(self.send("Alex"))
            await asyncio.wait_for(started.wait(), 2)
            queued = asyncio.create_task(self.send("his loans"))
            await asyncio.sleep(0)
            try:
                self.assertFalse(queued.done())
                await asyncio.wait_for(self.send("Linda", other), 2)
                await self.send("her loans", other)
            finally:
                release.set()
                await asyncio.gather(first, queued)
        self.assertEqual(seen, [("Alex", None), ("Linda", None), ("her loans", "linda"),
                                ("his loans", "alex")])
        self.assertIsNone(memory.current_turn.get())

    async def test_reset_does_not_detach_queued_requests(self):
        chat = memory.conversation(self.session)
        chat.business = memory.BusinessContext("alex")
        chat.pending = memory.Transfer("alex", "linda")
        chat.remember("first", "reply")
        with patch.object(type(routes.agent_executor), "ainvoke", return_value={"output": "ok"}) as invoke:
            async with chat.serialized():
                reset = asyncio.create_task(memory.clear_conversation(self.session))
                queued = asyncio.create_task(self.send("new"))
                await asyncio.sleep(0)
            await asyncio.gather(reset, queued)
        self.assertIs(memory.conversation(self.session), chat)
        self.assertEqual(invoke.call_args.args[0]["chat_history"], [])
        self.assertIsNone(invoke.call_args.args[0]["reference_username"])
        self.assertIsNone(chat.pending)
        self.assertEqual(chat.history.messages[0].content, "new")

    async def test_idle_expiry_eviction_and_busy_response(self):
        with patch.object(memory, "MAX_SESSIONS", 2):
            first = memory.conversation(self.session)
            first.business = memory.BusinessContext("alex")
            first.last_used -= memory.IDLE_SECONDS
            replacement = memory.conversation(self.session)
            self.assertIsNone(replacement.business.username)
            other = uuid4()
            memory.conversation(other)
            replacement.last_used -= 1
            newest = memory.conversation(uuid4())
            self.assertNotIn(self.session, memory._sessions)
            async with newest.serialized(), memory.conversation(other).serialized():
                with self.assertRaises(routes.HTTPException) as exc:
                    await self.send("test")
                self.assertEqual(exc.exception.status_code, 503)

    async def test_failed_turn_discards_work_and_an_intervening_message_cancels_approval(self):
        chat = memory.conversation(self.session)
        chat.business = memory.BusinessContext("alex")
        chat.pending = memory.Transfer("alex", "linda")

        async def fail(data):
            turn = memory.current_turn.get()
            turn.observe("linda")
            turn.proposal = memory.Transfer("linda", "alex")
            raise ValueError("failed tool")

        with patch.object(type(routes.agent_executor), "ainvoke", side_effect=fail), \
                self.assertLogs(routes.logger, level="ERROR"), self.assertRaises(routes.HTTPException):
            await self.send("Linda")
        self.assertIsNone(memory.current_turn.get())
        self.assertEqual(chat.business.username, "alex")
        self.assertEqual(chat.history.messages, [])
        self.assertIn("no pending", await self.send("Yes"))

    async def test_exact_expiry_and_concurrent_confirmation(self):
        chat = memory.conversation(self.session)
        with patch("src.api.routes.monotonic", return_value=400), \
                patch("src.core.backend_client.requests") as http:
            chat.pending = memory.Transfer("alex", "linda", created=100)
            self.assertIn("no pending", await self.send("Yes"))
            http.get.assert_not_called()
            chat.pending = memory.Transfer("alex", "linda", created=101)
            http.get.side_effect = [Mock(status_code=200, **{"json.return_value": True}),
                                    Mock(status_code=200, **{"json.return_value": {"hasLoans": True, "loanCount": 2}})]
            http.post.return_value.status_code = 200
            answers = await asyncio.gather(self.send("Yes"), self.send("Confirm"))
            self.assertEqual(sum("Successfully" in a for a in answers), 1)
            self.assertEqual(sum("no pending" in a for a in answers), 1)
            http.post.assert_called_once()
