"""Real training PDFs and graph with simulated provider boundaries."""
import json
from copy import deepcopy
from unittest.mock import Mock, patch
from uuid import uuid4

from langchain_core.messages import AIMessage

from test_application import document
from test_application_extraction import ApplicationFixture, EXTRACT, fact
from src.core import memory
from src.core.token_usage import TokenCallback
from src.review import extraction, policy

POLICY = EXTRACT + "/policy"
COMMON = ["Application form", "Income summary"]
BUSINESS = [*COMMON, "Business profile", "Cash-flow summary"]


class PolicyTests(ApplicationFixture):
    @classmethod
    def setUpClass(cls):
        cls.library = policy.ingest()

    def setUp(self):
        super().setUp()
        self.rules = self.enterContext(patch.object(policy, "ingest", return_value=deepcopy(self.library)))
        self.model = Mock()
        self.enterContext(patch.object(policy.chat, "client", return_value=(self.model, Mock())))
        self.choice = dict(required_items=BUSINESS, review_owner="Enterprise desk", business_days=4)
        self.policy_headers = {**self.headers, "Content-Type": "application/json", "X-Share-Policy-Product": "mistral"}

        def respond(*args, **kwargs):
            TokenCallback().on_chat_model_start({}, [], run_id=uuid4())
            return AIMessage(content=json.dumps(self.choice))
        self.model.invoke.side_effect = respond

    def prepare(self, product="Business loan", names=BUSINESS, extra=(), received="7 December 2026"):
        facts = [fact("product", product), fact("amount", "USD 48,000"), fact("rate", "6.5% fixed"),
                 fact("term", "36 months"), fact("received", received), fact("reference", "BN-911")]
        for name in names:
            day = "9 December 2026" if name == "Cash-flow summary" else "7 December 2026"
            facts.append(fact("item:" + name, day, f"{name} received {day}", 2))
        facts.extend(extra)
        data = document(*(" ".join(f.quote for f in facts if f.page == page) or "End" for page in (1, 2)))

        def extract(job):
            TokenCallback().on_chat_model_start({}, [], run_id=uuid4())
            return extraction.Extraction(task=job.task, facts=tuple(facts))
        self.worker.side_effect = extract
        self.assertEqual(self.validate(data), "valid")
        self.assertEqual(self.post(data).status_code, 200)

    def check(self, revision=1, **headers):
        return self.api.post(POLICY, headers={**self.policy_headers, **headers}, json={"revision": revision})

    def recover(self, revision=1):
        return self.api.get(POLICY, headers=self.headers, params={"revision": revision})

    def test_complete_uses_cited_tables_and_sends_no_file_or_session(self):
        self.prepare()
        result = self.check()
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        body = result.json()
        self.assertEqual(body["decisions"][-1]["step"], "cite")
        self.assertEqual(body["model_calls"], 1)
        report = body["checklist"]
        self.assertEqual((report["owner"], report["business_days"]), ("Enterprise desk", 4))
        self.assertEqual(report["items"][-1], dict(name="Cash-flow summary", page=2, received="2026-12-09"))
        self.assertEqual([(c["document_id"], c["version"], c["page"]) for c in report["clauses"]],
                         [("DOC-012", "1.0", 2), ("DOC-012", "1.0", 3), ("SLA-009", "2.0", 2), ("SLA-009", "2.0", 3)])
        self.assertIn("Product Target Clock starts", report["clauses"][2]["quote"])
        self.assertIn("documented hold", report["clauses"][3]["quote"])
        messages, = self.model.invoke.call_args.args
        self.assertEqual(json.loads(messages[1].content), {"product": "Business loan", "clauses": report["clauses"]})
        self.assertEqual(set(self.model.invoke.call_args.kwargs), {"response_format"})
        for private in (str(self.session), "BN-911", "48,000", "7 December 2026"):
            self.assertNotIn(private, str(messages))

    def test_missing_item_withholds_target_and_replays_without_cancelling_later_transfer(self):
        self.prepare(names=BUSINESS[:-1])
        chat = memory.conversation(self.session)
        chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.recover().status_code, 410)
        self.assertIsNotNone(chat.pending)
        body = self.check().json()
        self.assertTrue(body["transfer_cancelled"])
        self.assertIsNone(chat.pending)
        self.assertEqual(body["decisions"][-1]["step"], "needs_evidence")
        report = body["checklist"]
        self.assertEqual([i["name"] for i in report["items"] if not i["received"]], ["Cash-flow summary"])
        self.assertIsNone(report["business_days"])
        self.assertEqual(len(report["clauses"]), 2)
        later = chat.pending = memory.Transfer("alex", "jack")
        for response in (self.check(), self.recover()):
            self.assertEqual(response.json(), dict(body, replayed=True, model_calls=0, transfer_cancelled=False))
        self.assertIs(chat.pending, later)
        self.model.invoke.assert_called_once()
        self.api.delete(self.reset)
        self.assertEqual(self.recover().status_code, 410)

    def test_selection_uses_exact_page_and_reopening_invalidates_receipt(self):
        self.prepare("Equipment loan", extra=(fact("product", "Business loan", page=2),))
        self.assertEqual(self.check().status_code, 422)
        self.model.invoke.assert_not_called()
        self.assertEqual(self.answer(dict(revision=1, key="product", action="select", evidence_index=1)).status_code, 200)
        self.assertEqual(self.check().status_code, 409)
        self.assertEqual(self.check(2).json()["checklist"]["product_page"], 2)
        self.assertEqual(self.answer(dict(revision=2, key="product", action="reopen")).status_code, 200)
        self.assertEqual(self.recover(2).status_code, 409)
        self.assertEqual(self.check(3).status_code, 422)
        self.model.invoke.assert_called_once()

    def test_no_client_facts_foreign_origin_wrong_session_or_implicit_consent(self):
        self.prepare()
        for key, value, code in (("X-Share-Policy-Product", "", 422), ("Origin", "https://outside.example", 403),
                                 ("X-Review-Session", str(uuid4()), 410), ("X-Validation-Request", str(uuid4()), 410),
                                 ("X-Review-Request", str(uuid4()), 410)):
            self.assertEqual(self.check(**{key: value}).status_code, code)
        for payload in ({"revision": True}, {"revision": 1, "product": "Personal loan"}):
            self.assertEqual(self.api.post(POLICY, headers=self.policy_headers, json=payload).status_code, 422)
        self.rules.assert_not_called()
        self.model.invoke.assert_not_called()

    def test_unknown_product_does_not_fall_back_to_business(self):
        self.prepare("Equipment loan")
        self.assertEqual(self.check().json()["issue"], "unsupported_product")
        self.model.invoke.assert_not_called()

    def test_stale_policy_stops_before_model(self):
        self.prepare()
        self.rules.return_value["active"]["DOC-012@1.0"]["review_due"] = "2026-12-07"
        self.assertEqual(self.check().json()["issue"], "unavailable_rules")
        self.model.invoke.assert_not_called()

    def test_duplicate_active_edition_is_not_a_tiebreak(self):
        self.prepare()
        active = self.rules.return_value["active"]
        active["SLA-009@3.0"] = dict(active["SLA-009@2.0"], version="3.0")
        self.assertEqual(self.check().json()["issue"], "unavailable_rules")
        self.model.invoke.assert_not_called()

    def test_wrong_receipt_label_cannot_complete_file(self):
        self.prepare(names=BUSINESS[:-1], extra=(fact("item:Cash-flow summary", "7 December 2026",
                                                      "Income summary received 7 December 2026", 2),))
        body = self.check().json()
        self.assertEqual(body["issue"], "uncertain_receipt")
        self.assertIsNone(body["checklist"])

    def test_unsupported_policy_result_cannot_be_saved_even_if_model_was_correct(self):
        self.prepare()
        graph = self.api.app.state.policy_graph
        run = graph.run

        def inconsistent(*args):
            result = run(*args)
            altered = result.checklist.model_copy(update={"business_days": 5})
            return result.model_copy(update={"checklist": altered})

        with patch.object(graph, "run", side_effect=inconsistent):
            self.assertEqual(self.check().status_code, 503)
        self.assertEqual(self.recover().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_final_checklist_rechecks_document_owner_and_clause_support(self):
        self.prepare()
        report = policy.Checklist.model_validate_json(json.dumps(self.check().json()["checklist"]))
        for change in (dict(owner="Housing desk"), dict(items=report.items[:-1]),
                       dict(items=report.items[::-1]), dict(clauses=report.clauses[::-1]),
                       dict(as_of="2026-12-08"),
                       dict(clauses=(*report.clauses[:3], report.clauses[3].model_copy(
                           update={"quote": "No documented hold rule."})))):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                policy.Checklist.model_validate(report.model_copy(update=change))
        self.model.invoke.assert_called_once()

    def test_bad_model_response_is_withheld(self):
        self.prepare()
        self.choice["business_days"] = 5
        body = self.check().json()
        self.assertEqual(body["decisions"][-1]["step"], "manual_review")
        self.assertEqual(body["issue"], "unverified")
        self.assertIsNone(body["checklist"])

    def test_timeout_does_not_repeat_paid_work(self):
        self.prepare()
        self.model.invoke.side_effect = TimeoutError("private")
        response = self.check()
        self.assertEqual(response.status_code, 504)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.check().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_home_and_personal_rules_and_incomplete_selection(self):
        for product, owner, days, extra in (("Home loan", "Housing desk", 5, ["Property summary", "Valuation"]),
                                            ("Personal loan", "Consumer desk", 2, ["Expense summary"])):
            with self.subTest(product=product):
                self.key, self.check_id = uuid4(), uuid4()
                for headers in (self.headers, self.policy_headers):
                    headers.update({"X-Review-Request": str(self.key), "X-Validation-Request": str(self.check_id)})
                self.choice = dict(required_items=COMMON + extra, review_owner=owner, business_days=days)
                self.prepare(product, COMMON + extra)
                result = self.check().json()["checklist"]
                self.assertEqual((result["owner"], result["business_days"]), (owner, days))
        self.choice["required_items"] = COMMON
        with self.assertRaises(ValueError):
            policy.Selection(**self.choice)
