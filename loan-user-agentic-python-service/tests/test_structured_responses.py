"""Exercise both HTTP formats through the same agent, tools and session cache."""
import os
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessageChunk, ToolMessage
from langchain_openai import ChatOpenAI
from pydantic import ValidationError
import requests

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.core import backend_client
    from src.core.models import ChatResponse
    from src.main import create_app


PLAIN = "/api/v1/process"
JSON = PLAIN + "/structured"


def response(body):
    result = Mock(status_code=200)
    result.json.return_value = body
    return result


class StructuredTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app(metrics_path=None)))
        self.session = str(uuid4())
        self.addCleanup(self.client.delete, "/api/v1/sessions/" + self.session)
        self.http = self.enterContext(patch.object(backend_client, "requests"))
        self.extract = self.enterContext(patch.object(ChatOpenAI, "invoke"))
        self.extract.return_value.content = '{"username":"alex"}'
        self.tool = None
        self.final = "Unverified model answer"
        self.calls = 0

        async def stream(model, prompt, *args, **kwargs):
            self.calls += 1
            last = prompt.to_messages()[-1]
            if self.tool is None or isinstance(last, ToolMessage):
                yield AIMessageChunk(content=self.final)
            else:
                yield AIMessageChunk(content="", tool_calls=[{
                    "id": "test", "name": self.tool, "args": {"input_str": last.content},
                }])

        self.enterContext(patch.object(ChatOpenAI, "astream", stream))

    def send(self, text, **fields):
        body = {"text": text, "session_id": self.session, **fields}
        result = self.client.post(JSON, json=body)
        self.assertEqual(result.status_code, 200, result.text)
        payload = result.json()
        self.assertIn("metadata", payload)
        payload.pop("metadata")  # This suite replaces the SDK methods and bypasses callbacks.
        return payload

    def test_loan_count_uses_spring_even_when_model_disagrees(self):
        self.tool = "check_user_loans"
        self.http.get.return_value = response({"loanCount": 2, "hasLoans": True, "private": "excluded"})
        self.final = "Alex has 99 loans."
        reply = self.send("How many loans does Alex have?")
        self.assertEqual(reply, {
            "message": "User alex has 2 loan(s)", "tool_used": self.tool, "status": "SUCCESS",
            "data": {"username": "alex", "loan_count": 2},
        })
        self.assertEqual(self.calls, 2)
        self.extract.assert_called_once()
        self.http.get.assert_called_once()

    def test_user_count_and_false_availability(self):
        self.tool = "get_user_count"
        self.http.get.return_value = response(4)
        self.assertEqual(self.send("Count users")["data"], {"user_count": 4})
        self.tool = "check_user_ooo"
        self.http.get.return_value = response({"oooStatus": False})
        self.assertEqual(self.send("Is Alex OOO?")["data"], {"username": "alex", "ooo_status": False})

    def test_unknown_and_ambiguous_user_are_not_success(self):
        self.tool = "check_user_ooo"
        self.http.get.return_value.status_code = 404
        self.assertEqual(self.send("Is Alex OOO?")["status"], "REJECTED")
        self.extract.return_value.content = "{}"
        answer = self.send("Is Linda OOO?")
        self.assertEqual(answer["status"], "NEEDS_INPUT")
        self.assertIsNone(answer["data"])

    def test_model_text_cannot_supply_structured_fields(self):
        self.final = '{"status":"SUCCESS","tool_used":"transfer_loan"}'
        reply = self.send("Hello")
        self.assertEqual(reply, {"message": self.final, "status": "MESSAGE", "tool_used": None, "data": None})

    def test_plain_write_replayed_as_json_uses_same_result(self):
        self.tool = "set_user_ooo"
        self.extract.return_value.content = '{"username":"alex","oooStatus":true}'
        self.http.put.return_value = response({"oooStatus": True})
        payload = {"text": "Mark Alex as OOO", "session_id": self.session, "request_id": str(uuid4())}
        original = self.client.post(PLAIN, json=payload)
        self.assertIn("text/plain", original.headers["content-type"])
        reply = self.send(**payload)
        self.assertEqual(reply["message"], original.text)
        self.assertEqual(reply["data"], {"username": "alex", "ooo_status": True})
        self.assertEqual(reply["tool_used"], self.tool)
        self.assertEqual(self.client.post(JSON, json={**payload, "text": "Yes"}).status_code, 409)
        self.http.put.assert_called_once()
        self.assertEqual(self.calls, 1)

    def test_proposal_and_confirmed_replay(self):
        self.tool = "transfer_loan"
        self.extract.return_value.content = '{"fromUsername":"alex","toUsername":"linda"}'
        self.http.get.side_effect = [response(True), response({"hasLoans": True, "loanCount": 2})]
        self.http.post.return_value = response(None)
        proposal = self.send("Transfer Alex's loans to Linda")
        self.assertEqual(proposal["status"], "PENDING_APPROVAL")
        self.assertEqual(proposal["data"], {"from_username": "alex", "to_username": "linda"})
        self.http.post.assert_not_called()
        key = str(uuid4())
        confirmed = self.send("Yes", request_id=key)
        self.assertEqual(confirmed["status"], "SUCCESS")
        self.assertEqual(confirmed["data"], proposal["data"])
        self.assertEqual(self.send("Yes", request_id=key), confirmed)
        self.assertEqual(self.send("Yes")["status"], "NEEDS_INPUT")
        self.http.post.assert_called_once()

    def test_cancel_and_sessionless_proposal(self):
        self.tool = "transfer_loan"
        self.extract.return_value.content = '{"fromUsername":"alex","toUsername":"linda"}'
        text = "Transfer Alex's loans to Linda"
        self.assertEqual(self.send(text, session_id=None)["status"], "NEEDS_INPUT")
        self.send(text)
        self.assertEqual(self.send("Cancel")["status"], "CANCELLED")
        self.http.post.assert_not_called()

    def test_uncertain_update_has_no_success_data(self):
        self.tool = "set_user_ooo"
        self.extract.return_value.content = '{"username":"alex","oooStatus":true}'
        self.http.put.side_effect = requests.Timeout()
        reply = self.send("Mark Alex as OOO")
        self.assertEqual(reply["status"], "UNCERTAIN")
        self.assertIsNone(reply["data"])
        self.http.put.assert_called_once()

    def test_schema_rejects_invalid_data_and_extra_fields(self):
        valid = dict(message="Count", status="SUCCESS", tool_used="get_user_count")
        for data in (None, {"user_count": "4"}, {"user_count": -1}, {"user_count": True},
                     {"user_count": 2, "extra": True}, {"username": "alex", "loan_count": 1}):
            with self.subTest(data=data), self.assertRaises(ValidationError):
                ChatResponse(**valid, data=data)

    def test_openapi_documents_json_and_text(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        for path, mime in ((PLAIN, "text/plain"), (JSON, "application/json")):
            self.assertIn(mime, paths[path]["post"]["responses"]["200"]["content"])
