"""Use the real intake, policy and exception graphs with a simulated Mistral boundary."""
import json
from unittest.mock import patch
from uuid import uuid4

from src.core import memory
from src.review import exceptions
from src.review.supervisor import Decision, Observation, Supervisor
from test_application_extraction import fact
from test_application_policy import BUSINESS, COMMON, COMPLETE_REFS, DOCUMENT_REFS, POLICY, PolicyFixture

URL = POLICY + "/exceptions"
SHARE = "X-Share-Exception-Evidence"


class ExceptionFixture(PolicyFixture):
    def ready(self, complete=True, *, amount="USD 48,000"):
        self.prepare(names=BUSINESS if complete else BUSINESS[:-1], amount=amount)
        if not complete:
            self.choice.update(business_days=None, rule_refs=DOCUMENT_REFS.copy())
        self.assertEqual(self.check().status_code, 200)
        self.choice = dict(action="check_documents" if complete else "request_receipts",
                           missing=[] if complete else ["Cash-flow summary"],
                           supporting_rule="all_required" if complete else "if_missing")
        self.model.invoke.reset_mock()

    def review(self, revision=1, **headers):
        return self.api.post(URL, headers={**self.headers, SHARE: "mistral", **headers},
                             params={"revision": revision})

    def read(self):
        return self.api.get(URL, headers=self.headers, params={"revision": 1})


class ExceptionTests(ExceptionFixture):
    def test_complete_draft_uses_exact_policy_and_weekdays(self):
        self.ready()
        answer = self.review()
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.headers["cache-control"], "no-store")
        data = answer.json()
        self.assertEqual(data["decisions"], [{"step": "exceptions", "reason": "policy_verified"},
                                              {"step": "draft", "reason": "review_ready"}])
        self.assertEqual(data["model_calls"], 1)
        self.assertEqual(data["validation"]["checks"][0]["count"], 4)
        draft = data["draft"]
        self.assertEqual(draft["recommendation"], self.choice)
        self.assertEqual(draft["day_zero"], "2026-12-09")
        self.assertEqual(draft["counted_days"], ["2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"])
        self.assertEqual([s["page"] for s in draft["sources"]], [2, 3, 2, 3])
        self.assertEqual([s["document_id"] for s in draft["sources"]], ["DOC-012"]*2 + ["SLA-009"]*2)
        self.assertEqual([i["page"] for i in draft["items"]], [2]*4)
        messages = self.model.invoke.call_args.args[0]
        payload = json.loads(messages[-1].content)
        self.assertEqual(set(payload), {"required", "reported", "rules"})
        self.assertEqual(payload["reported"], BUSINESS)
        self.assertEqual(set(payload["rules"]), {"all_required", "if_missing"})
        self.assertEqual(set(self.model.invoke.call_args.kwargs), {"response_format"})
        for private in (str(self.session), "2026", "BN-911", "48,000", "6.5%", "Business loan"):
            self.assertNotIn(private, str(messages))

    def test_missing_requests_only_the_unsupported_receipt(self):
        self.ready(False)
        body = self.review().json()
        self.assertEqual(body["decisions"][-1]["step"], "needs_evidence")
        self.assertEqual(body["draft"]["recommendation"], self.choice)
        self.assertEqual(body["draft"]["counted_days"], [])
        self.assertIsNone(body["draft"]["day_zero"])
        self.assertNotIn("SLA-009", str(body))
        self.assertNotIn("Cash-flow summary", json.loads(self.model.invoke.call_args.args[0][-1].content)["reported"])

    def test_wrong_action_is_withheld(self):
        self.ready(False)
        self.choice.update(action="check_documents", missing=[], supporting_rule="all_required")
        body = self.review().json()
        self.assertIsNone(body["draft"])
        self.assertEqual(body["decisions"][-1]["step"], "manual_review")
        self.assertFalse(body["validation"]["checks"][0]["output_valid"])
        self.assertIsNone(self.read().json()["draft"])
        self.model.invoke.assert_called_once()

    def test_extra_model_fields_are_never_returned(self):
        self.ready()
        self.choice["deadline"] = "private unsupported content"
        reply = self.review()
        self.assertIsNone(reply.json()["draft"])
        self.assertNotIn("private", reply.text)

    def test_no_policy_or_unresolved_policy_stops_before_call(self):
        self.prepare()
        self.assertEqual(self.review().status_code, 410)
        self.rules.return_value["active"]["SLA-009@3.0"] = dict(
            self.rules.return_value["active"]["SLA-009@2.0"], version="3.0")
        self.assertEqual(self.check().json()["issue"], "overlapping_editions")
        self.assertEqual(self.review().status_code, 422)
        self.model.invoke.assert_not_called()

    def test_correction_clears_the_previous_exception_review(self):
        self.prepare("Equipment loan", extra=(fact("product", "Business loan", page=2),))
        self.assertEqual(self.answer(dict(revision=1, key="product", action="select", evidence_index=1)).status_code, 200)
        self.assertEqual(self.check(2).status_code, 200)
        self.choice = dict(action="check_documents", missing=[], supporting_rule="all_required")
        self.assertEqual(self.review(2).json()["draft"]["product_page"], 2)
        self.assertEqual(self.answer(dict(revision=2, key="product", action="reopen")).status_code, 200)
        receipt = memory.conversation(self.session).review_receipt(self.key)
        self.assertIsNone(receipt.exception_result)
        self.assertFalse(receipt.exception_started)
        self.assertEqual(self.review(2).status_code, 409)
        self.assertEqual(self.review(3).status_code, 422)
        self.assertEqual(self.model.invoke.call_count, 2)

    def test_home_file_uses_only_the_effective_five_day_rule(self):
        items = COMMON + ["Property summary", "Valuation"]
        self.prepare("Home loan", items)
        self.choice = dict(required_items=items, review_owner="Housing desk", business_days=5,
                           rule_refs=dict(COMPLETE_REFS, document_row="R1", target_row="B1"))
        self.assertEqual(self.check().status_code, 200)
        self.choice = dict(action="check_documents", missing=[], supporting_rule="all_required")
        draft = self.review().json()["draft"]
        self.assertEqual(draft["day_zero"], "2026-12-07")
        self.assertEqual(draft["counted_days"][-1], "2026-12-14")
        self.assertEqual(len(draft["counted_days"]), 5)
        self.assertEqual(draft["sources"][2], dict(document_id="SLA-009", version="2.0", section="1", page=2))

    def test_consent_binding_and_revision_before_reserving_a_call(self):
        self.ready()
        chat = memory.conversation(self.session)
        pending = chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.read().status_code, 410)
        self.assertEqual(self.review(**{SHARE: ""}).status_code, 422)
        self.assertEqual(self.review(2).status_code, 409)
        self.assertEqual(self.review(Origin="https://example.org").status_code, 403)
        self.assertEqual(self.review(**{"X-Review-Session": str(uuid4())}).status_code, 410)
        self.assertEqual(self.review(**{"X-Validation-Request": str(uuid4())}).status_code, 410)
        headers = {**self.headers, SHARE: "mistral"}
        self.assertEqual(self.api.post(URL+"?revision=1&revision=2", headers=headers).status_code, 422)
        self.assertEqual(self.api.post(URL+"?revision=1", headers=headers, json={"revision": 2}).status_code, 422)
        for k in (SHARE, "X-Review-Request"):
            dup = list(headers.items()) + [(k, headers[k])]
            self.assertEqual(self.api.post(URL+"?revision=1", headers=dup).status_code, 422)
        self.assertIs(chat.pending, pending)
        self.model.invoke.assert_not_called()
        self.assertTrue(self.review().json()["transfer_cancelled"])
        self.assertIsNone(chat.pending)

    def test_recovery_preserves_new_transfer_and_reset_discards_review(self):
        self.ready()
        first = self.review().json()
        chat = memory.conversation(self.session)
        pending = chat.pending = memory.Transfer("alex", "linda")
        for response in (self.read(), self.review()):
            self.assertEqual(response.json(), dict(first, replayed=True, model_calls=0, transfer_cancelled=False))
        self.assertIs(chat.pending, pending)
        self.api.delete(self.reset)
        self.assertEqual(self.read().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_changed_evidence_blocks_selection_and_replay(self):
        self.ready()
        section = self.rules.return_value["active"]["SLA-009@2.0"]["sections"][0]
        original = section["text"]
        section["text"] = original.replace("4 business days", "3 business days")
        self.assertEqual(self.review().status_code, 412)
        self.model.invoke.assert_not_called()
        section["text"] = original
        self.assertEqual(self.review().status_code, 200)
        section["text"] = original.replace("4 business days", "3 business days")
        self.assertEqual(self.read().status_code, 412)
        self.assertEqual(self.review().status_code, 412)
        self.model.invoke.assert_called_once()

    def test_source_change_during_call_blocks_publication_and_retry(self):
        self.ready()
        section = self.rules.return_value["active"]["SLA-009@2.0"]["sections"][0]
        original = section["text"]
        reply = self.model.invoke.side_effect

        def change_rule(*args, **kwargs):
            section["text"] = original.replace("4 business days", "3 business days")
            return reply(*args, **kwargs)

        self.model.invoke.side_effect = change_rule
        self.assertEqual(self.review().status_code, 412)
        self.assertIsNone(memory.conversation(self.session).review_receipt(self.key).exception_result)
        section["text"] = original
        self.assertEqual(self.verify().json()["exception_status"], "unavailable")
        self.assertEqual(self.read().status_code, 410)
        self.assertEqual(self.review().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_verification_distinguishes_saved_review_from_unused_consent(self):
        self.ready()
        self.assertIsNone(self.verify().json()["exception_status"])
        self.assertEqual(self.review().status_code, 200)
        verified = self.verify().json()
        self.assertEqual(verified["exception_status"], "saved")
        self.assertNotIn("draft", verified)
        self.assertTrue(self.read().json()["replayed"])
        self.model.invoke.assert_called_once()

    def test_tampered_counted_days_cannot_be_recovered(self):
        self.ready()
        self.review()
        receipt = memory.conversation(self.session).review_receipt(self.key)
        saved = receipt.exception_result
        wrong = saved.draft.model_copy(update={"counted_days": ("2026-12-12",)})
        receipt.exception_result = saved.model_copy(update={"draft": wrong})
        self.assertEqual(self.read().status_code, 412)
        self.model.invoke.assert_called_once()

    def test_timeout_cannot_resubmit(self):
        self.ready()
        self.model.invoke.side_effect = TimeoutError("private")
        self.assertEqual(self.review().status_code, 504)
        self.assertEqual(self.review().status_code, 410)
        self.assertEqual(self.read().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_mismatched_assignment_cannot_issue_draft(self):
        self.ready()
        real = exceptions.propose

        def wrong(task, report):
            return real(task.model_copy(update={"case_id": uuid4()}), report)
        with patch.object(exceptions, "propose", side_effect=wrong):
            self.assertIsNone(self.review().json()["draft"])

    def test_supervisor_cannot_bypass_verification_or_budget(self):
        self.assertEqual(Supervisor("exceptions", 2, 0).decide((), None).reason, "call_limit")
        start = Decision(step="exceptions", reason="policy_verified")
        invalid = exceptions.SUPERVISOR.decide((start,), Observation("exceptions", "checklist_ready"))
        self.assertEqual(invalid.step, "manual_review")
        self.ready()
        receipt = memory.conversation(self.session).review_receipt(self.key)
        with self.assertRaises(ValueError):
            self.api.app.state.exception_graph.checked_run(receipt.policy_result, self.session, None, False)
        self.model.invoke.assert_not_called()
