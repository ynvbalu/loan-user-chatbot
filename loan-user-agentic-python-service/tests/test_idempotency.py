"""Synthetic request, tool and approval replay scenarios."""
import asyncio
import os
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

import requests

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.api import routes
    from src.core import backend_client, memory, tools
    from src.core.models import UserInput


def response(body):
    result = Mock(status_code=200)
    result.json.return_value = body
    return result


class IdempotencyTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = uuid4()
        self.addAsyncCleanup(memory.clear_conversation, self.session)
        self.http = self.enterContext(patch.object(backend_client, "requests"))
        self.http.put.return_value = response({"oooStatus": True})
        self.http.get.side_effect = [
            response(True), response({"hasLoans": True, "loanCount": 2}),
        ]
        self.http.post.return_value = response(None)
        self.model = self.enterContext(patch.object(tools, "llm"))
        self.model.invoke.return_value.content = '{"username":"alex","oooStatus":true}'
        self.agent = self.enterContext(patch.object(type(routes.agent_executor), "ainvoke"))

        async def update(data):
            return {"output": await asyncio.to_thread(tools.set_user_ooo.invoke, {"input_str": data["input"]})}

        self.agent.side_effect = update

    def message(self, text="Mark Alex as OOO"):
        return UserInput(session_id=self.session, request_id=uuid4(), text=text)

    async def test_concurrent_duplicate_and_fresh_request(self):
        message = self.message()
        first, second = await asyncio.gather(routes.process_input(message), routes.process_input(message))
        self.assertEqual(first, second)
        self.assertIn("Successfully", first)
        self.assertEqual(len(memory.conversation(self.session).history.messages), 2)
        self.agent.assert_awaited_once()
        self.http.put.assert_called_once()
        await routes.process_input(self.message())
        keys = [c.kwargs["headers"]["Idempotency-Key"] for c in self.http.put.call_args_list]
        self.assertEqual(len(set(keys)), 2)

    async def test_replay_and_conflict_leave_new_pending_approval_intact(self):
        message = self.message()
        first = await routes.process_input(message)
        chat = memory.conversation(self.session)
        pending = chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(await routes.process_input(message), first)
        with self.assertRaises(routes.HTTPException) as error:
            await routes.process_input(message.model_copy(update={"text": "Yes"}))
        self.assertEqual(error.exception.status_code, 409)
        self.assertIs(chat.pending, pending)
        self.http.post.assert_not_called()

    async def test_equivalent_strategy_replays_and_changed_strategy_cannot_repeat_a_write(self):
        message = self.message()
        with patch.object(routes.settings, "RAG_ENABLED", True), patch.object(
                routes.settings, "RAG_SEARCH_STRATEGIES", {"semantic", "keyword"}):
            first = await routes.process_input(message)
            explicit = UserInput(**{**message.model_dump(), "search_strategy": "semantic"})
            self.assertEqual(await routes.process_input(explicit), first)
            changed = UserInput(**{**message.model_dump(), "search_strategy": "keyword"})
            with self.assertRaises(routes.HTTPException) as error:
                await routes.process_input(changed)
            self.assertEqual(error.exception.status_code, 409)
        self.agent.assert_awaited_once()
        self.http.put.assert_called_once()

    async def test_confirmation_keeps_proposal_key_and_replays_without_another_transfer(self):
        self.model.invoke.return_value.content = '{"fromUsername":"alex","toUsername":"linda"}'

        async def propose(data):
            return {"output": tools.transfer_loan.invoke({"input_str": data["input"]})}

        self.agent.side_effect = propose
        proposal = self.message("Transfer Alex's loans to Linda")
        await routes.process_input(proposal)
        chat = memory.conversation(self.session)
        pending = chat.pending
        self.assertIsNotNone(pending.operation_id)
        await routes.process_input(proposal)
        self.assertIs(chat.pending, pending)
        yes = self.message("Yes")
        first, second = await asyncio.gather(routes.process_input(yes), routes.process_input(yes))
        self.assertIn("Successfully transferred", first)
        self.assertEqual(first, second)
        self.http.post.assert_called_once()
        self.assertEqual(self.http.post.call_args.kwargs["headers"]["Idempotency-Key"], str(pending.operation_id))
        self.assertIn("no pending", await routes.process_input(self.message("Yes")))

    async def test_sessionless_and_named_submissions_are_isolated(self):
        message = self.message()
        independent = message.model_copy(update={"session_id": None})
        await routes.process_input(message)
        await routes.process_input(independent)
        await routes.process_input(independent)
        self.assertEqual(self.http.put.call_count, 2)
        keys = [c.kwargs["headers"]["Idempotency-Key"] for c in self.http.put.call_args_list]
        self.assertNotEqual(keys[0], keys[1])

    async def test_backend_key_survives_loss_of_python_reply(self):
        message = self.message()
        await routes.process_input(message)
        await memory.clear_conversation(self.session)
        await routes.process_input(message)
        self.assertEqual(self.http.put.call_count, 2)
        headers = [c.kwargs["headers"] for c in self.http.put.call_args_list]
        self.assertEqual(headers[0], headers[1])

    async def test_legacy_messages_are_independent_but_repeated_tools_are_guarded(self):
        async def twice(data):
            args = {"input_str": data["input"]}
            results = await asyncio.gather(*(asyncio.to_thread(tools.set_user_ooo.invoke, args) for _ in range(2)))
            self.assertEqual(results[0], results[1])
            return {"output": results[0]}

        self.agent.side_effect = twice
        message = UserInput(text="Mark Alex as OOO", session_id=self.session)
        await routes.process_input(message)
        await routes.process_input(message)
        self.assertEqual(self.http.put.call_count, 2)
        self.assertNotIn("headers", self.http.put.call_args.kwargs)

    async def test_repeated_transfer_tool_after_timeout_is_not_replayed(self):
        text = "Transfer loans from Alex to Linda"
        self.model.invoke.return_value.content = '{"fromUsername":"alex","toUsername":"linda"}'
        self.http.post.side_effect = requests.Timeout()
        token = memory.current_turn.set(memory.Turn(text))
        try:
            first = tools.transfer_loan.invoke({"input_str": text})
            self.assertIn("may have completed", first)
            self.assertEqual(first, tools.transfer_loan.invoke({"input_str": text}))
            self.assertIn("Only one", tools.set_user_ooo.invoke({"input_str": "Mark Alex as OOO"}))
        finally:
            memory.current_turn.reset(token)
        self.http.post.assert_called_once()
        self.http.put.assert_not_called()

    async def test_interrupted_write_cannot_be_resubmitted(self):
        async def interrupted(data):
            backend_client.deadline.get().write_started = True
            raise TimeoutError()

        self.agent.side_effect = interrupted
        message = self.message()
        first = await routes.process_input(message)
        self.assertIn("may have completed", first)
        self.assertEqual(first, await routes.process_input(message))
        self.agent.assert_awaited_once()

    async def test_reply_retention_and_reset(self):
        chat = memory.conversation(self.session)
        first = uuid4()
        chat.record(first, memory.Reply(b"x", "old", created=0))
        with patch.object(memory, "monotonic", return_value=memory.IDLE_SECONDS):
            self.assertIsNone(chat.replay(first))
        with patch.object(memory, "MAX_REPLIES", 1):
            chat.record(first, memory.Reply(b"x", "old"))
            chat.record(uuid4(), memory.Reply(b"y", "new"))
            self.assertIsNone(chat.replay(first))
        await memory.clear_conversation(self.session)
        self.assertFalse(chat.replies)
