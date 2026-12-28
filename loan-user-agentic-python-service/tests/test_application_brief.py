"""One verified local snapshot across the three specialists."""
from uuid import uuid4

import test_application_flags as flags
import test_application_holds as holds
from test_application_exceptions import ExceptionFixture, POLICY
from test_application_extraction import fact
from src.core import memory

URL = POLICY + "/brief"


class BriefTests(ExceptionFixture):
    def brief(self, hold=0, flag=0, revision=1, **headers):
        return self.api.get(URL, headers={**self.headers, **headers}, params={
            "revision": revision, "hold_version": hold, "flag_version": flag,
        })

    def start(self, complete=True):
        self.ready(complete)
        self.assertEqual(self.review().status_code, 200)

    def upload(self, endpoint, data, version=0):
        response = self.api.put(endpoint, headers=self.headers, params={"revision": 1, "version": version},
                                content=data)
        self.assertEqual(response.status_code, 200)

    def test_complete_snapshot_is_read_only_and_bound_to_same_session(self):
        self.start()
        chat = memory.conversation(self.session)
        pending = chat.pending = memory.Transfer("alex", "jack")
        response = self.brief()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        result = response.json()
        self.assertEqual(result, self.brief().json())
        self.assertEqual(result["action"], "check_documents")
        self.assertEqual(result["facts"]["amount"], {"page": 1, "value": "48,000.00"})
        self.assertEqual(result["policy"]["checklist"]["owner"], "Enterprise desk")
        self.assertEqual(result["review"]["draft"]["counted_days"][-1], "2026-12-15")
        self.assertIsNone(result["flags"])
        for item in (result, result["review"], result["policy"]):
            self.assertEqual(item["model_calls"], 0)
        self.assertIs(chat.pending, pending)
        self.model.invoke.assert_called_once()
        for header in ("X-Review-Session", "X-Review-Request", "X-Validation-Request"):
            self.assertEqual(self.brief(**{header: str(uuid4())}).status_code, 410)
        self.assertEqual(self.brief(revision=2).status_code, 409)

    def test_missing_receipt_blocks_calendar_and_asks_for_the_specific_item(self):
        self.start(False)
        result = self.brief().json()
        self.assertEqual(result["action"], "request_receipts")
        draft = result["review"]["draft"]
        self.assertEqual(draft["recommendation"]["missing"], ["Cash-flow summary"])
        self.assertEqual(draft["counted_days"], [])
        self.assertIsNone(draft["baseline"])

    def test_hold_flag_and_receipts_use_one_current_snapshot(self):
        self.start()
        self.upload(holds.URL, holds.register(holds.FRIDAY, holds.FRIDAY.replace("H-1", "H-2")))
        self.assertEqual(self.brief().status_code, 409)
        self.upload(flags.URL, flags.report(flags.ONE, "F-1 | Open"))
        self.assertEqual(self.brief(1).status_code, 409)
        self.rules.reset_mock()
        result = self.brief(1, 1).json()
        self.rules.assert_called_once()
        draft = result["review"]["draft"]
        self.assertEqual(draft["counted_days"][-1], "2026-12-16")
        self.assertEqual(draft["excluded_days"], ["2026-12-11"])
        self.assertEqual(result["flags"]["referral"]["role"], "Senior loan officer")
        self.assertEqual(result["flags"]["hold_version"], 1)
        self.upload(holds.URL, holds.register(holds.FRIDAY.replace("Full day", "Half day")), 1)
        self.assertEqual(self.brief(1, 1).status_code, 409)
        updated = self.brief(2, 1).json()
        self.assertEqual(updated["review"]["draft"]["counted_days"][-1], "2026-12-15")
        self.assertEqual(updated["flags"]["hold_version"], 2)
        self.model.invoke.assert_called_once()

    def test_urgent_warning_survives_unresolved_flags_and_rule_failure(self):
        self.start(False)
        self.upload(flags.URL, flags.report("Critical | Yes"))
        result = self.brief(flag=1).json()
        self.assertEqual(result["action"], "urgent")
        self.assertEqual(result["flags"]["referral"], "tier_required")
        self.assertIsNone(result["review"]["draft"]["day_zero"])
        del self.rules.return_value["active"]["RISK-008@1.0"]
        partial = self.brief(flag=1).json()
        self.assertEqual(partial["action"], "urgent")
        self.assertTrue(partial["policy"]["flag_urgent"])
        self.assertIsNone(partial["flags"])

    def test_role_withheld_independently_from_timing(self):
        self.start()
        self.upload(flags.URL, flags.report("Open count | 0"))
        self.assertEqual(self.brief(flag=1).json()["action"], "check_flags")
        self.upload(flags.URL, flags.report(flags.ZERO), 1)
        del self.rules.return_value["active"]["AUTH-007@1.0"]
        body = self.brief(flag=2).json()
        self.assertEqual(body["action"], "check_authority")
        self.assertEqual(body["flags"]["referral"], "matrix_unverified")
        self.assertEqual(body["review"]["draft"]["baseline"], "2026-12-15")

    def test_conflicting_policy_gives_a_handoff_without_inventing_a_deadline(self):
        self.prepare()
        self.rules.return_value["active"]["SLA-009@3.0"] = dict(
            self.rules.return_value["active"]["SLA-009@2.0"], version="3.0")
        self.assertEqual(self.check().json()["issue"], "overlapping_editions")
        result = self.brief().json()
        self.assertEqual(result["action"], "manual_review")
        self.assertIsNone(result["policy"]["checklist"])
        self.assertIsNone(result["review"])
        self.model.invoke.assert_not_called()

    def test_selected_terms_reopening_and_changed_policy(self):
        self.prepare(extra=(fact("amount", "USD 350,001", page=2),))
        self.assertEqual(self.answer(dict(revision=1, key="amount", action="select", evidence_index=1)).status_code, 200)
        self.assertEqual(self.check(2).status_code, 200)
        self.assertEqual(self.brief(revision=2).status_code, 422)
        self.choice = dict(action="check_documents", missing=[], supporting_rule="all_required")
        self.assertEqual(self.review(2).status_code, 200)
        result = self.brief(revision=2).json()
        self.assertEqual(result["facts"]["amount"], {"value": "350,001.00", "page": 2})
        del self.rules.return_value["active"]["SLA-009@2.0"]
        self.assertEqual(self.brief(revision=2).status_code, 412)
        self.assertEqual(self.answer(dict(revision=2, key="amount", action="reopen")).status_code, 200)
        self.assertEqual(self.brief(revision=2).status_code, 409)

    def test_query_and_body_are_strict(self):
        self.start()
        url = URL + "?revision=1&hold_version=0&flag_version=0"
        for suffix in ("&revision=1", "&hold_version=0", "&flag_version=0", "&other=1"):
            self.assertIn(self.api.get(url + suffix, headers=self.headers).status_code, (409, 422))
        self.assertEqual(self.api.request("GET", url, headers=self.headers, content=b"x").status_code, 422)
        self.assertEqual(self.api.get(URL + "?revision=1", headers=self.headers).status_code, 422)
