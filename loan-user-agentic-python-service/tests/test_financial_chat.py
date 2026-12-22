"""Both real chat endpoints, with offline retrieval and classification transports."""
import os
import unittest
from threading import Event
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

with patch.dict(os.environ, {"MISTRAL_API_KEY": "offline", "OPENAI_API_KEY": "offline"}):
    from src.api import routes
    from src.config import settings
    from src.config.provider import Provider
    from src.core import memory
    from src.main import create_app
    from src.rag import chat, financial_search

URL = "/api/v1/process"
SOURCES = "/api/v1/financial/sources"
REVIEW = "/api/v1/review/evidence"


def hit(source="regulation", anchor="b-2", quote="Records:"):
    va = source == "historical_manual"
    citation = dict(authority=source, anchor=anchor, historical=va,
                    edition="2017-06-09" if va else "2023-04-19",
                    source_id="VA-26-3" if va else "CFPB-1024.40",
                    url="https://invalid.example/", parent_anchors=[])
    if va:
        citation["page"] = 19
    return dict(citation=citation, text=quote)


class FinancialChatTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(settings, "LLM_PROVIDER", Provider.MISTRAL))
        self.enterContext(patch.object(settings, "FINANCIAL_CHAT_ENABLED", True))
        self.client = self.enterContext(TestClient(create_app(metrics_path=None)))
        self.session = uuid4()
        self.addCleanup(self.client.delete, "/api/v1/sessions/" + str(self.session))
        self.model = Mock()
        self.model.invoke.return_value = AIMessage(content='{"parts":[["E1"]]}')
        self.enterContext(patch.object(chat, "client", return_value=(self.model, Mock())))
        self.search = self.enterContext(patch.object(financial_search, "run", return_value={
            "candidates": [hit()], "prompt_tokens": 8,
        }))
        self.agent = self.enterContext(patch.object(routes, "agent_executor"))
        self.transfer = self.enterContext(patch.object(routes, "execute_transfer"))
        self.addCleanup(self.agent.ainvoke.assert_not_called)
        self.addCleanup(self.transfer.assert_not_called)

    def send(self, *, plain=False, **fields):
        body = {"text": "Which records?", "financial_source": "regulation",
                "session_id": str(self.session), **fields}
        return self.client.post(URL if plain else URL + "/structured", json=body)

    def review_client(self, enabled=True):
        with patch.dict(os.environ, REVIEW_GRAPH_ENABLED=str(enabled)):
            return self.enterContext(TestClient(create_app(metrics_path=None)))

    def question(self):
        return dict(text="Which records?", financial_source="regulation",
                    request_id=str(uuid4()), session_id=str(self.session))

    def test_document_graph_only_accepts_explicit_public_questions(self):
        body = self.question()
        disabled = self.review_client(False)
        self.assertEqual(disabled.get("/api/v1/review/sources").json(), [])
        self.assertEqual(disabled.post(REVIEW, json=body).status_code, 404)
        api = self.review_client()
        self.assertEqual(api.get("/api/v1/review/sources").json(), api.get(SOURCES).json())
        for change in (dict(financial_source=None), dict(scenario="complete"), dict(text=" "),
                       dict(search_strategy="semantic"), dict(session_id=None), dict(text="€" * 700)):
            self.assertEqual(api.post(REVIEW, json={**body, **change}).status_code, 422)
        with patch.object(settings, "FINANCIAL_CHAT_ENABLED", False):
            self.assertEqual(api.post(REVIEW, json=body).status_code, 404)
        self.search.assert_not_called()
        self.model.invoke.assert_not_called()

    def test_review_retrieves_verifies_and_replays_without_a_second_charge(self):
        api, body = self.review_client(), self.question()
        session = memory.conversation(self.session)
        session.pending = memory.Transfer("alex", "linda")
        result = api.post(REVIEW, json=body).json()
        self.assertEqual(result["steps"], ["retrieve", "assess", "cite"])
        self.assertEqual(result["validation"], {"revision": 1, "checks": [
            {"worker": "retrieve", "input_valid": True, "output_valid": True, "count": 1},
            {"worker": "assess", "input_valid": True, "output_valid": True, "count": 1},
        ]})
        self.assertNotIn(str(self.session), str(result))
        self.assertNotIn("case_id", str(result))
        self.assertEqual(result["supervisor"], [
            {"step": "retrieve", "reason": "source_selected"},
            {"step": "assess", "reason": "passages_found"},
            {"step": "cite", "reason": "verified"},
        ])
        self.assertEqual(result["metadata"]["tool_calls"], 1)
        self.assertEqual(result["data"]["source"], "regulation")
        self.assertEqual(result["request_id"], body["request_id"])
        self.assertFalse(result["replayed"])
        self.assertTrue(result["transfer_cancelled"])
        self.assertIsNone(session.pending)
        self.assertFalse(session.history.messages)
        session.pending = later = memory.Transfer("tom", "linda")
        replay = api.post(REVIEW, json=body).json()
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["supervisor"], result["supervisor"])
        self.assertEqual(replay["validation"], result["validation"])
        self.assertEqual(replay["metadata"]["tool_calls"], 0)
        for change in (dict(text="Something else"), dict(financial_source="historical_manual")):
            self.assertEqual(api.post(REVIEW, json={**body, **change}).status_code, 409)
        self.assertEqual(api.post(URL, json=body).status_code, 409)
        self.assertIs(session.pending, later)
        self.search.assert_called_once_with("Which records?", issuer="CFPB", authority="regulation", live=True)
        self.model.invoke.assert_called_once()

    def test_empty_scope_skips_the_model_and_replays_the_short_path(self):
        self.search.return_value = {"candidates": [], "status": "empty_scope", "eligible": 0}
        api, body = self.review_client(), self.question()
        result = api.post(REVIEW, json=body).json()
        self.assertEqual(result["steps"], ["retrieve", "insufficient"])
        self.assertEqual(result["validation"]["checks"], [
            {"worker": "retrieve", "input_valid": True, "output_valid": True, "count": 0}])
        self.assertEqual(result["supervisor"][-1]["reason"], "no_passages")
        self.assertEqual(result["metadata"]["model_calls"], 0)
        self.assertIsNone(result["data"])
        replay = api.post(REVIEW, json=dict(body, replay_only=True)).json()
        self.assertEqual(replay["supervisor"], result["supervisor"])
        self.search.assert_called_once()
        self.model.invoke.assert_not_called()

    def test_call_and_step_limits_stop_before_the_next_paid_operation(self):
        from src.review.supervisor import Supervisor

        for steps, calls, reason in ((1, 2, "step_limit"), (3, 1, "call_limit")):
            with patch("src.review.evidence.SUPERVISOR", Supervisor("retrieve", steps, calls)):
                api = self.review_client()
            result = api.post(REVIEW, json=self.question()).json()
            self.assertEqual(result["steps"], ["retrieve", "manual_review"])
            self.assertEqual(result["supervisor"][-1]["reason"], reason)
            self.assertIsNone(result["data"])
        self.assertEqual(self.search.call_count, 2)
        self.model.invoke.assert_not_called()

    def test_missing_worker_update_cannot_trigger_assessment(self):
        with patch("src.review.evidence._retrieve", lambda _: {}):
            api = self.review_client()
        result = api.post(REVIEW, json=self.question()).json()
        self.assertEqual(result["steps"], ["retrieve", "manual_review"])
        self.assertEqual(result["supervisor"][-1]["reason"], "no_progress")
        self.assertEqual(result["metadata"]["tool_calls"], 0)
        self.assertFalse(result["validation"]["checks"][0]["output_valid"])
        self.model.invoke.assert_not_called()

    @patch.object(settings, "RAG_RETRIEVAL_DETAILS_ENABLED", True)
    def test_invalid_passage_in_shortlist_blocks_assessment_before_any_selection(self):
        api = self.review_client()
        stale = hit()
        stale["citation"]["edition"] = "2020-01-01"
        for other in (stale, hit("historical_manual", "2.06"), hit(quote="   "),
                      hit(anchor="40-b-Interp-1"), {}, None):
            with self.subTest(kind=type(other).__name__), patch("src.core.retrieval_details.RetrievalTrace.finish") as finish:
                self.search.return_value = {"candidates": [hit(), other]}
                result = api.post(REVIEW, json=self.question()).json()
                finish.assert_not_called()
                self.assertEqual(result["steps"], ["retrieve", "manual_review"])
                self.assertEqual(result["supervisor"][-1]["reason"], "invalid_passages")
                self.assertIsNone(result["data"])
                self.assertIsNone(result.get("retrieval"))
        self.model.invoke.assert_not_called()

    def test_invalid_va_page_section_pair_is_not_sent_to_the_model(self):
        self.search.return_value = {"candidates": [hit("historical_manual", "2.05")]}  # Page 19 belongs to 2.06.
        api = self.review_client()
        body = dict(self.question(), financial_source="historical_manual")
        result = api.post(REVIEW, json=body).json()
        self.assertEqual(result["steps"], ["retrieve", "manual_review"])
        replay = api.post(REVIEW, json=dict(body, replay_only=True)).json()
        self.assertEqual(replay["supervisor"], result["supervisor"])
        self.assertTrue(replay["replayed"])
        self.search.assert_called_once()
        self.model.invoke.assert_not_called()

    def test_untrusted_selection_goes_to_manual_review(self):
        api = self.review_client()
        for decision, chosen in [("supported", [-1]), ("supported", [True]), ("supported", [0, 0]),
                                 ("supported", []), ("transfer_loan", [0])]:
            with patch("src.core.financial_chat.assess", return_value=(decision, chosen)):
                result = api.post(REVIEW, json=self.question()).json()
            self.assertEqual(result["steps"], ["retrieve", "assess", "manual_review"])
            self.assertEqual(result["supervisor"][-1]["reason"], "unverified")
            self.assertEqual(result["status"], "MESSAGE")
            self.assertIsNone(result["data"])

    def test_selection_edition_is_rechecked_before_citing(self):
        def alter_edition(question, hits, *_):
            hits[0]["citation"]["edition"] = "unknown"
            return "supported", [0]

        with patch("src.core.financial_chat.assess", side_effect=alter_edition):
            result = self.review_client().post(REVIEW, json=self.question()).json()
        self.assertEqual(result["steps"], ["retrieve", "assess", "manual_review"])
        self.assertEqual(result["supervisor"][-1]["reason"], "unverified")
        self.assertIsNone(result["data"])

    def test_changed_passage_text_cannot_be_cited_or_leak_on_replay(self):
        def alter_text(question, hits, *_):
            hits[0]["text"] = "Changed after retrieval"
            return "supported", [0]

        api, body = self.review_client(), self.question()
        with patch("src.core.financial_chat.assess", side_effect=alter_text) as assess:
            for retry in (False, True):
                result = api.post(REVIEW, json=dict(body, replay_only=retry)).json()
                self.assertEqual(result["steps"][-1], "manual_review")
                self.assertFalse(result["validation"]["checks"][-1]["output_valid"])
                self.assertNotIn("Changed after retrieval", str(result))
                self.assertIsNone(result["data"])
                self.assertIsNone(result.get("retrieval"))
            assess.assert_called_once()
        self.assertEqual(self.search.return_value["candidates"][0]["text"], "Records:")

    def test_invalid_report_fields_duplicates_and_mismatched_filters_stop_before_model(self):
        api = self.review_client()
        for change in (dict(extra="private value"), dict(prompt_tokens=True), dict(candidates=[hit(), hit()]),
                       dict(issuer="VA"), dict(authority="official_interpretation"), dict(edition="1999-01-01"),
                       dict(candidates=[dict(hit(), rank=3)]), dict(candidates=[dict(hit(), override="private value")])):
            self.search.return_value = {"candidates": [hit()], **change}
            result = api.post(REVIEW, json=self.question()).json()
            self.assertEqual(result["steps"], ["retrieve", "manual_review"])
            self.assertFalse(result["validation"]["checks"][0]["output_valid"])
            self.assertNotIn("private value", str(result))
        self.model.invoke.assert_not_called()

    def test_inconsistent_retrieval_metadata_stops_before_assessment(self):
        api = self.review_client()
        for change in (dict(collection="different"), dict(eligible=0), dict(eligible=True),
                       dict(candidates=[], status="empty_scope", eligible=1),
                       dict(candidates=[], edition="1999-01-01"), dict(candidates=[], source_id="VA-26-3")):
            with self.subTest(fields=tuple(change)):
                self.search.return_value = {"candidates": [hit()], **change}
                result = api.post(REVIEW, json=self.question()).json()
                self.assertEqual(result["steps"], ["retrieve", "manual_review"])
                self.assertFalse(result["validation"]["checks"][0]["output_valid"])
                self.assertIsNone(result.get("retrieval"))
        self.model.invoke.assert_not_called()

    def test_repeated_passage_with_different_ids_cannot_reach_assessment(self):
        api = self.review_client()
        first, second = hit(), hit()
        first["citation"]["chunk_id"] = "a" * 64
        second["citation"]["chunk_id"] = "b" * 64
        self.search.return_value = {"candidates": [first, second]}
        result = api.post(REVIEW, json=self.question()).json()
        self.assertEqual(result["steps"], ["retrieve", "manual_review"])
        self.assertFalse(result["validation"]["checks"][0]["output_valid"])
        self.model.invoke.assert_not_called()

    def test_distinct_extracts_at_the_same_location_remain_eligible(self):
        api = self.review_client()
        self.search.return_value = {
            "collection": financial_search.FINANCIAL.name, "issuer": "CFPB", "authority": "regulation",
            "source_id": "CFPB-1024.40", "edition": "2023-04-19", "status": "candidates", "eligible": 2,
            "candidates": [hit(quote="First extract."), hit(quote="Second extract.")],
        }
        with patch("src.core.financial_chat.assess", return_value=("supported", [0, 1])):
            result = api.post(REVIEW, json=self.question()).json()
        self.assertEqual(result["steps"], ["retrieve", "assess", "cite"])
        self.assertEqual([c["quote"] for c in result["data"]["citations"]], ["First extract.", "Second extract."])

    def test_case_state_and_specialist_outputs_are_never_client_overrides(self):
        api = self.review_client()
        for key in ("case_id", "revision", "checks", "decisions", "observation", "chosen", "validation"):
            result = api.post(REVIEW, json={**self.question(), key: "private value"})
            self.assertEqual(result.status_code, 422)
            self.assertNotIn("private value", result.text)
        self.search.assert_not_called()

    def test_lost_reply_recovery_cannot_restart_paid_work_after_reset_or_eviction(self):
        api, body = self.review_client(), self.question()
        recovery = dict(body, replay_only=True)
        self.assertEqual(api.post(REVIEW, json=body).status_code, 200)
        self.assertTrue(api.post(REVIEW, json=recovery).json()["replayed"])
        changed = dict(recovery, text="A different question")
        self.assertEqual(api.post(REVIEW, json=changed).status_code, 409)
        session = memory.conversation(self.session)
        with patch.object(memory, "MAX_REPLIES", 1):
            session.reserve_review(uuid4(), "complete")
        session.pending = later = memory.Transfer("tom", "linda")
        self.assertEqual(api.post(REVIEW, json=recovery).status_code, 410)
        self.assertIs(session.pending, later)
        self.assertEqual(api.delete("/api/v1/sessions/" + str(self.session)).status_code, 204)
        self.assertEqual(api.post(REVIEW, json=recovery).status_code, 410)
        self.assertFalse(memory.conversation(self.session).reviews)
        self.assertEqual(api.post(REVIEW, json=dict(body, replay_only="false")).status_code, 422)
        self.search.assert_called_once()
        self.model.invoke.assert_called_once()

    def test_document_graph_has_no_synthetic_fallback_or_retry(self):
        api = self.review_client()
        self.model.invoke.return_value = AIMessage(content='{"parts":[[]]}')
        body = dict(self.question(), financial_source="historical_manual")
        self.search.return_value = {"candidates": [hit("historical_manual", "2.06")]}
        result = api.post(REVIEW, json=body).json()
        self.assertEqual(result["steps"], ["retrieve", "assess", "insufficient"])
        self.assertEqual(result["supervisor"][-1]["reason"], "unsupported")
        self.assertEqual(result["validation"]["checks"][-1],
                         {"worker": "assess", "input_valid": True, "output_valid": True, "count": 0})
        self.assertEqual(result["status"], "MESSAGE")
        self.assertIsNone(result["data"])
        self.search.assert_called_once_with("Which records?", issuer="VA", authority="historical_manual", live=True)
        for error, code in [(TimeoutError(), 504), (RuntimeError("private error"), 503)]:
            self.search.side_effect = error
            body = self.question()
            reply = api.post(REVIEW, json=body)
            self.assertEqual(reply.status_code, code)
            self.assertNotIn("private", reply.text)
            self.assertEqual(api.post(REVIEW, json=body).status_code, 503)
        self.assertEqual(self.search.call_count, 3)
        self.model.invoke.assert_called_once()

    def test_capabilities_disabled_unknown_mixed_and_oversized(self):
        self.assertEqual(self.client.get(SOURCES).json(),
                         ["regulation", "official_interpretation", "historical_manual"])
        for field in [dict(search_strategy="semantic"), dict(financial_source="unknown"),
                      dict(text="€" * 700)]:
            self.assertEqual(self.send(**field).status_code, 422)
        with patch.object(settings, "LLM_PROVIDER", Provider.OPENAI):
            self.assertEqual(self.client.get(SOURCES).json(), [])
            self.assertEqual(self.send().status_code, 422)
        settings.FINANCIAL_CHAT_ENABLED = False
        self.assertEqual(self.client.get(SOURCES).json(), [])
        self.assertEqual(self.send(plain=True).status_code, 422)
        self.search.assert_not_called()
        self.model.invoke.assert_not_called()

    @patch.object(settings, "RAG_RETRIEVAL_DETAILS_ENABLED", True)
    def test_scoped_replay_and_plain_text(self):
        key = str(uuid4())
        reply = self.send(request_id=key).json()
        self.assertEqual(reply["tool_used"], "search_financial_documents")
        self.assertEqual(reply["status"], "SUCCESS")
        self.assertNotIn("retrieval", reply)
        self.assertEqual(reply["metadata"]["tool_calls"], 1)
        self.assertEqual(reply["data"]["embedding_tokens"], 8)
        self.assertIn("consumerfinance.gov/rules-policy/regulations/1024/40/#b-2", reply["message"])
        self.assertNotIn("invalid.example", reply["message"])
        self.assertEqual(self.send(plain=True, request_id=key).text, reply["message"])
        self.assertEqual(self.send(request_id=key).json()["metadata"]["tool_calls"], 0)
        for other in ("historical_manual", "official_interpretation", None):
            self.assertEqual(self.send(request_id=key, financial_source=other).status_code, 409)
        self.search.assert_called_once_with("Which records?", issuer="CFPB", authority="regulation", live=True)
        self.model.invoke.assert_called_once()

    def test_document_timeout_keeps_the_request_id_and_newer_approval(self):
        key = str(uuid4())
        self.search.side_effect = TimeoutError
        first = self.send(request_id=key).json()
        self.assertEqual(first["status"], "TIMEOUT")
        session = memory.conversation(self.session)
        proposal = session.pending = memory.Transfer("one", "two")
        self.assertEqual(self.send(request_id=key, plain=True).text, first["message"])
        self.assertEqual(self.search.call_count, 1)
        self.assertIs(session.pending, proposal)
        for other in ("historical_manual", None):
            self.assertEqual(self.send(request_id=key, financial_source=other).status_code, 409)
        self.search.side_effect = None
        self.assertEqual(self.send(request_id=str(uuid4())).json()["status"], "SUCCESS")
        self.assertIsNone(session.pending)

    def test_deadline_while_worker_is_running_cannot_repeat_search(self):
        key = str(uuid4())
        started, release = Event(), Event()

        def wait_for_release(*args, **kwargs):
            started.set()
            release.wait(3)
            raise TimeoutError

        self.search.side_effect = wait_for_release
        try:
            with patch.object(routes, "TURN_TIMEOUT_SECONDS", 0.15):
                self.assertEqual(self.send(request_id=key).json()["status"], "TIMEOUT")
            self.assertTrue(started.is_set())
            self.search.side_effect = None
            replay = self.send(request_id=key).json()
            self.assertEqual(replay["status"], "TIMEOUT")
            self.assertEqual(replay["metadata"]["tool_calls"], 0)
            self.search.assert_called_once()
        finally:
            release.set()

    def test_cfpb_numeric_paragraphs_in_document_order(self):
        self.search.return_value = {"candidates": [hit(anchor="a-14"), hit(anchor="a-9")]}
        self.model.invoke.return_value = AIMessage(content='{"parts":[["E1","E2"]]}')
        refs = self.send().json()["data"]["citations"]
        self.assertEqual([ref["anchor"] for ref in refs], ["a-9", "a-14"])

    def test_history_and_approval_isolation_even_for_yes(self):
        session = memory.conversation(self.session)
        session.remember("business question", "private result")
        session.pending = memory.Transfer("one", "two")
        session.last_read_tool = "check_user_ooo"
        self.assertEqual(self.send(text="yes").json()["tool_used"], "search_financial_documents")
        self.assertIsNone(session.pending)
        self.assertIsNone(session.last_read_tool)
        self.assertEqual(len(session.history.messages), 2)
        self.assertNotIn("private result", str(self.model.invoke.call_args))
        self.assertEqual(self.send(text="confirm", financial_source=None).json()["status"], "NEEDS_INPUT")

    def test_archive_and_interpretations(self):
        for scope, issuer in [("historical_manual", "VA"), ("official_interpretation", "CFPB")]:
            self.search.return_value = {"candidates": [hit(scope, "2.06" if issuer == "VA" else "40-a-Interp-1")]}
            response = self.send(financial_source=scope).json()
            self.search.assert_called_with("Which records?", issuer=issuer, authority=scope, live=True)
            self.assertEqual(response["data"]["historical"], issuer == "VA")
            if issuer == "VA":
                self.assertIn("Historical reference only", response["message"])
                self.assertIn("2017-06-09", response["message"])
                self.assertIn("web.archive.org", response["message"])
                self.assertIn("#page=19", response["message"])
            else:
                self.assertIn("official interpretations", response["message"])

    def test_guard_rejects_missing_contact_and_partial_answer(self):
        for text, labels in [("What is the phone number?", '[["E1"]]'),
                             ("Who and when?", '[["E1"],[]]')]:
            self.model.invoke.return_value = AIMessage(content='{"parts":' + labels + '}')
            answer = self.send(text=text).json()
            self.assertEqual(answer["status"], "MESSAGE")
            self.assertIsNone(answer["data"])
            self.assertNotIn("Records:", answer["message"])

    def test_missing_parent_and_recovered_parent(self):
        child = hit(anchor="b-2-i", quote="First item")
        child["citation"].update(requires_lead_in=True, parent_anchors=["b", "b-2"])
        self.search.return_value = {"candidates": [child]}
        self.assertEqual(self.send().json()["status"], "MESSAGE")
        parent = hit()
        parent["citation"]["parent_anchors"] = ["b"]
        self.search.return_value["candidates"].append(parent)
        answer = self.send().json()
        self.assertEqual([ref["anchor"] for ref in answer["data"]["citations"]], ["b-2", "b-2-i"])

    def test_invalid_model_scope_timeout_and_service_failure_are_closed(self):
        self.model.invoke.return_value = AIMessage(content='{"parts":[["E7"]]}')
        self.assertEqual(self.send().json()["status"], "ERROR")
        self.model.invoke.return_value = AIMessage(content='{"parts":[["E1"]]}')
        self.assertEqual(self.send(financial_source="historical_manual").json()["status"], "ERROR")
        self.search.side_effect = RuntimeError("sensitive detail")
        response = self.send().json()
        self.assertEqual(response["status"], "ERROR")
        self.assertNotIn("sensitive detail", response["message"])
        self.search.side_effect = TimeoutError
        self.assertEqual(self.send().json()["status"], "TIMEOUT")
