import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.core.skills import SkillError, discover_skills, select_skills


with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
    from langchain_openai import ChatOpenAI
    from src.core import agent, tools
    from src.core.memory import Turn, current_turn


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "fixture" / "SKILL.md"
        self.path.parent.mkdir()
        self.text = """---
name: fixture
description: Count records
version: 1.0.0
allowed-tools: [read]
triggers: [inventory]
---
Only read the inventory.
"""
        self.path.write_text(self.text, encoding="utf-8")

    def test_new_directory_is_discovered_and_body_loaded_on_demand(self):
        catalog = discover_skills({"read"}, self.root)
        self.assertEqual(select_skills(catalog, "../fixture/SKILL.md"), ())
        self.assertNotIn("instructions", vars(catalog[0]))
        skill, = select_skills(catalog, "Show INVENTORY!")
        self.assertEqual(skill.instructions, "Only read the inventory.")
        self.assertEqual(skill.meta.allowed_tools, ("read",))

    def test_invalid_metadata_and_unknown_tools_fail_closed(self):
        for invalid in ("", self.text.replace("1.0.0", "latest"), self.text.replace("inventory]", "'' ]"),
                        self.text.replace("[read]", "[delete]"), self.text.replace("triggers:", "hook: x\ntriggers:"),
                        self.text.split("Only read")[0]):
            with self.subTest(invalid=invalid):
                self.path.write_text(invalid, encoding="utf-8")
                with self.assertRaises(SkillError):
                    discover_skills({"read"}, self.root)

    def test_duplicate_names(self):
        other = self.root / "other"
        other.mkdir()
        (other / "SKILL.md").write_text(self.text, encoding="utf-8")
        with self.assertRaisesRegex(SkillError, "Duplicate"):
            discover_skills({"read"}, self.root)

    def test_path_outside_root_is_rejected_before_open(self):
        original = Path.resolve

        def resolve(path):
            return self.root.parent / "outside" if path == self.path else original(path)

        with patch.object(Path, "resolve", resolve), patch.object(Path, "open") as opened:
            with self.assertRaisesRegex(SkillError, "outside"):
                discover_skills({"read"}, self.root)
            opened.assert_not_called()


class SkillBehaviorTest(unittest.TestCase):
    def setUp(self):
        self.backend = self.enterContext(patch("src.core.backend_client.requests"))
        self.backend.get.return_value.status_code = 200
        self.backend.put.return_value.status_code = 200
        self.extract = self.enterContext(patch.object(ChatOpenAI, "invoke"))

    def simulate(self, text, tool, extracted):
        self.extract.return_value = AIMessage(content=extracted)

        async def stream(model, prompt, *args, **kwargs):
            last = prompt.to_messages()[-1]
            if isinstance(last, ToolMessage):
                yield AIMessageChunk(content=last.content)
            else:
                yield AIMessageChunk(content="", tool_calls=[{
                    "id": "test", "name": tool, "args": {"input_str": text},
                }])

        token = current_turn.set(Turn(text))
        try:
            with patch.object(ChatOpenAI, "astream", stream):
                return asyncio.run(agent.create_agent().ainvoke({"input": text}))["output"]
        finally:
            current_turn.reset(token)

    def test_read_only_loan_analysis(self):
        self.backend.get.return_value.json.return_value = {"hasLoans": True, "loanCount": 2}
        answer = self.simulate("How many loans for Alex?", "check_user_loans", '{"username":"alex"}')
        self.assertIn("2 loan", answer)
        self.backend.get.assert_called_once()
        self.backend.put.assert_not_called()
        self.backend.post.assert_not_called()

    def test_read_scope_rejects_unadvertised_tool_before_execution(self):
        answer = self.simulate("Who owns these loans?", "transfer_loan", "{}")
        self.assertIn("clarify", answer)
        self.extract.assert_not_called()
        self.backend.post.assert_not_called()

    def test_ooo_question_cannot_be_rewritten_as_a_change(self):
        answer = self.simulate("Is Alex OOO?", "set_user_ooo", '{"username":"alex","oooStatus":true}')
        self.assertIn("explicitly", answer)
        self.backend.put.assert_not_called()

    def test_explicit_status_changes(self):
        for text, value in (("Mark Alex as OOO", True), ("Set Alex as available", False)):
            with self.subTest(text=text):
                self.backend.put.return_value.json.return_value = {"oooStatus": value}
                self.simulate(text, "set_user_ooo", '{"username":"alex","oooStatus":%s}' % str(value).lower())
                self.assertEqual(self.backend.put.call_args.kwargs["json"], {"oooStatus": value})
        self.assertEqual(self.backend.put.call_count, 2)

    def test_invalid_status_and_contradictions_never_write(self):
        for raw in ('{"username":"alex"}', '{"username":"alex","oooStatus":"true"}',
                    '{"username":"alex","oooStatus":false}', '{"username":"alex","oooStatus":1}'):
            self.simulate("Mark Alex as OOO", "set_user_ooo", raw)
        self.backend.put.assert_not_called()

    def test_selected_loans_and_unexpected_fields_cannot_create_an_approval(self):
        for text, raw in (
            ("Transfer loan #42 from Alex to Linda", '{"fromUsername":"alex","toUsername":"linda"}'),
            ("Move two loans from Alex to Linda", '{"fromUsername":"alex","toUsername":"linda"}'),
            ("Transfer loans from Alex to Linda", '{"fromUsername":"alex","toUsername":"linda","loanIds":[1]}'),
            ("Transfer loans from Alex to Linda", '{"fromUsername":1,"toUsername":"linda"}'),
        ):
            with self.subTest(text=text):
                answer = self.simulate(text, "transfer_loan", raw)
                self.assertNotIn("Reply Yes", answer)
        self.backend.get.assert_not_called()
        self.backend.post.assert_not_called()

    def test_in_office_source_is_rejected(self):
        self.backend.get.return_value.json.return_value = False
        answer = self.simulate("Transfer loans from Alex to Linda", "transfer_loan",
                               '{"fromUsername":"alex","toUsername":"linda"}')
        self.assertIn("Cannot transfer", answer)
        self.backend.post.assert_not_called()

    def test_ambiguous_loan_owner_does_not_trigger_a_guessed_lookup(self):
        answer = self.simulate("How many loans does he have?", "check_user_loans", '{"username":"alex"}')
        self.assertIn("Which username", answer)
        self.backend.get.assert_not_called()

    def test_concurrent_requests_and_followup_have_independent_skill_scopes(self):
        captured = {}

        async def stream(model, prompt, *args, **kwargs):
            messages = prompt.to_messages()
            await asyncio.sleep(0)
            captured[messages[-1].content] = (
                messages[0].content, {schema["function"]["name"] for schema in kwargs["tools"]}
            )
            yield AIMessageChunk(content="done")

        async def run():
            executor = agent.create_agent()
            await asyncio.gather(*(
                executor.ainvoke({"input": question}) for question in (
                    "Is Alex available?", "Transfer loans from Alex to Linda", "Count users"
                )
            ))
            await executor.ainvoke({
                "input": "What about Linda?",
                "chat_history": [HumanMessage(content="Is Alex available?"), AIMessage(content="Yes")],
            })
            await executor.ainvoke({
                "input": "How many?",
                "chat_history": [HumanMessage(content="Does Alex have loans?"), AIMessage(content="Yes")],
            })
            await executor.ainvoke({
                "input": "How many loans does he have?",
                "reference_username": "alex",
                "chat_history": [HumanMessage(content="Is Alex available?"), AIMessage(content="Yes")],
            })

        with patch.object(ChatOpenAI, "astream", stream):
            asyncio.run(run())
        expected = {
            "Is Alex available?": ("# OOO management", {"check_user_ooo", "set_user_ooo"}),
            "Transfer loans from Alex to Linda": (
                "# Loan reassignment", {"check_user_ooo", "check_user_loans", "transfer_loan"}
            ),
            "How many loans does he have?": ("# Loan analysis", {"check_user_loans"}),
            "What about Linda?": ("# OOO management", {"check_user_ooo"}),
            "How many?": ("# Loan analysis", {"check_user_loans"}),
            "Count users": ("", set()),
        }
        for question, (header, names) in expected.items():
            prompt, schemas = captured[question]
            self.assertEqual(schemas, names | {"get_user_count"})
            self.assertIn("Available skills:", prompt)
            for other, _ in expected.values():
                if other:
                    self.assertEqual(other in prompt, other == header)

    def test_selected_skill_text_is_part_of_required_budget(self):
        from src.core.context import ContextLimitExceeded, PromptBudget

        def cost(text):
            return 100 if "# Loan analysis" in text else 1

        with patch.object(agent, "budget", PromptBudget(50, cost)), patch.object(ChatOpenAI, "astream") as stream:
            with self.assertRaises(ContextLimitExceeded):
                asyncio.run(agent.create_agent().ainvoke({"input": "Does Alex have loans?"}))
            stream.assert_not_called()
