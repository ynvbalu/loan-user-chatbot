"""Exercise the flag review through the existing intake, exception and policy graphs."""
from uuid import uuid4

from src.core import memory
from test_application import document
import test_application_exceptions as exceptions
import test_application_holds as holds

URL = exceptions.URL + "/flags"
ZERO = "Critical | No\nOpen count | 0"
ONE = "Critical | No\nOpen count | 1\nF-1 | Open"


def report(*entries, reference="BN-911", day="2026-12-12"):
    return document(*(f"Training flag report | {reference} | {day} | {n}/{len(entries)}\n{row}"
                      for n, row in enumerate(entries, 1)))


class FlagTests(exceptions.ExceptionFixture):
    def put(self, pdf, version=0, revision=1, **headers):
        return self.api.put(URL, params={"revision": revision, "version": version},
                            headers={**self.headers, **headers}, content=pdf)

    def get(self):
        return self.api.get(URL, headers=self.headers, params={"revision": 1})

    def start(self, complete=True):
        self.ready(complete)
        return self.review().json()["draft"]

    def test_distinct_open_ids_keep_duplicate_pages_and_exclude_proven_closure(self):
        baseline = self.start()
        response = self.put(report(ONE, "f-1 | Open\nF-2 | Closed | 2026-12-11"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        data = response.json()
        finding = data["assessments"][0]
        self.assertEqual((finding["tier"], finding["open_ids"], finding["closed_ids"]),
                         ("Elevated", ["F-1"], ["F-2"]))
        self.assertEqual([r["page"] for r in finding["report"]["rows"] if r["key"] == "F-1"], [1, 2])
        self.assertEqual([(c["section"], c["page"]) for c in data["clauses"]],
                         [("1", 2), ("2", 3), ("5", 4), ("6", 5)])
        self.assertEqual(data["edition"]["document_id"], "RISK-008")
        self.assertEqual(data["model_calls"], 0)
        self.assertEqual(self.read().json()["draft"], baseline)
        self.model.invoke.assert_called_once()

    def test_zero_two_distinct_and_critical_override(self):
        self.start()
        for i, (rows, tier, urgent) in enumerate([
            (ZERO, "Standard", False),
            ("Critical | No\nOpen count | 2\nF1 | Open\nF2 | Open", "High", False),
            ("Critical | Yes\nOpen count | 0", "High", True),
        ]):
            current = self.put(report(rows), i).json()["assessments"][-1]
            self.assertEqual((current["tier"], current["urgent"]), (tier, urgent))
        self.assertEqual(self.verify().json()["flag_version"], 3)
        self.assertEqual(len(self.get().json()["assessments"]), 3)
        self.model.invoke.assert_called_once()

    def test_missing_evidence_never_means_zero_or_reuses_an_earlier_status(self):
        old = self.start()
        self.assertEqual(self.get().status_code, 404)
        self.put(report(ZERO))
        for i, (rows, problem, urgent) in enumerate([
            ("Open count | 0", "critical_missing", False),
            ("Critical | Yes", "count_missing", True),
            ("Critical | Unknown\nOpen count | 0", "critical_missing", False),
            ("Critical | No\nOpen count | 1", "count_mismatch", False),
            (ZERO + "\nCritical | Yes", "critical_conflict", True),
            (ONE + "\nOpen count | 2", "count_conflict", False),
        ], 1):
            finding = self.put(report(rows), i).json()["assessments"][-1]
            self.assertIn(problem, finding["problems"])
            self.assertIsNone(finding["tier"])
            self.assertEqual(finding["urgent"], urgent)
        self.assertEqual(self.read().json()["draft"], old)

    def test_disputed_and_unproven_closures_block_a_tier(self):
        self.start()
        for i, suffix in enumerate(("", " | 2026-12-12", " | 2026-12-13")):
            finding = self.put(report(ZERO, "F1 | Closed" + suffix), i).json()["assessments"][-1]
            self.assertEqual(finding["problems"], ["closure_unverified"])
            self.assertIsNone(finding["tier"])
        current = self.put(report(ONE, "F-1 | Closed | 2026-12-10"), 3).json()["assessments"][-1]
        self.assertEqual(current["disputed_ids"], ["F-1"])
        self.assertEqual(current["problems"], ["status_conflict"])
        self.assertIsNone(current["tier"])

    def test_replay_concurrency_and_pending_transfer(self):
        self.start()
        chat = memory.conversation(self.session)
        chat.pending = memory.Transfer("alex", "linda")
        original = report(ONE)
        result = self.put(original).json()
        self.assertTrue(result["transfer_cancelled"])
        pending = chat.pending = memory.Transfer("alex", "linda")
        for response in (self.put(original), self.get()):
            self.assertEqual(response.json(), dict(result, replayed=True, transfer_cancelled=False))
        self.assertEqual(self.put(report(ZERO)).status_code, 409)
        self.assertEqual(self.put(report(ZERO, day="2026-12-11"), 1).status_code, 422)
        self.assertIs(chat.pending, pending)
        self.assertEqual(self.put(report(ZERO), 1).status_code, 200)
        self.assertEqual(self.put(original).status_code, 409)
        self.assertEqual(self.get().json()["version"], 2)
        self.model.invoke.assert_called_once()

    def test_invalid_reports_are_atomic(self):
        self.start()
        self.put(report(ONE))
        for pdf in (b"broken", report(ZERO, reference="BN-9111"), report(ZERO, day="2026-12-14"),
                    report(ZERO, day="2026-02-30"), report("Unknown text"), report("A | Open | 2026-12-09"),
                    report("F1 | Closed | 2026-02-31"), report("Open count | -1"), report("Critical | Maybe"),
                    report("F1 | Open\n" * 101), document("Training flag report | BN-911 | 2026-12-12 | 1/2\n" + ZERO)):
            self.assertEqual(self.put(pdf, 1).status_code, 422)
        self.assertEqual(self.get().json()["version"], 1)

    def test_policy_drift_does_not_erase_the_calendar(self):
        original = self.start()
        pdf = report(ZERO)
        self.put(pdf)
        section = self.rules.return_value["active"]["RISK-008@1.0"]["sections"][0]
        section["text"] = section["text"].replace("Two or more", "Three or more")
        self.assertEqual(self.get().status_code, 424)
        self.assertEqual(self.put(pdf).status_code, 424)
        self.assertEqual(self.read().json()["draft"], original)
        self.model.invoke.assert_called_once()

    def test_critical_attention_even_with_incomplete_receipts(self):
        self.start(False)
        result = self.put(report("Critical | Yes")).json()["assessments"][0]
        self.assertTrue(result["urgent"])
        self.assertIsNone(result["tier"])
        self.assertIsNone(self.read().json()["draft"]["day_zero"])

    def test_session_binding_and_reset(self):
        self.ready()
        data = report(ONE)
        self.assertEqual(self.put(data).status_code, 422)
        self.review()
        for key in ("X-Review-Session", "X-Review-Request", "X-Validation-Request"):
            self.assertEqual(self.put(data, **{key: str(uuid4())}).status_code, 410)
        self.assertEqual(self.put(data, revision=2).status_code, 409)
        self.assertEqual(self.put(data, **{"X-Training-Only": "false"}).status_code, 422)
        self.assertEqual(self.put(data, Origin="https://example.org").status_code, 403)
        self.assertEqual(self.put(data, **{"Content-Type": "text/plain"}).status_code, 415)
        self.assertEqual(self.api.put(URL+"?revision=1&version=0&version=0", headers=self.headers,
                                      content=data).status_code, 422)
        self.assertEqual(self.put(data).status_code, 200)
        self.api.delete(self.reset)
        self.assertEqual(self.get().status_code, 410)

    def test_truncated_saved_report_cannot_be_verified_replayed_or_replaced(self):
        self.start()
        pdf = report(ZERO, "F1 | Closed | 2026-12-10")
        self.assertEqual(self.put(pdf).status_code, 200)
        chat = memory.conversation(self.session)
        receipt = chat.review_receipt(self.key)
        saved, = receipt.flag_reports
        receipt.flag_reports = (saved.model_copy(update={"rows": saved.rows[:-1]}),)
        pending = chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.get().status_code, 412)
        self.assertEqual(self.verify().status_code, 412)
        self.assertEqual(self.put(pdf).status_code, 412)
        self.assertEqual(self.put(report(ONE), 1).status_code, 412)
        self.assertIs(chat.pending, pending)
        self.assertEqual(len(receipt.flag_reports), 1)
        self.model.invoke.assert_called_once()

    def test_verification_keeps_critical_evidence_separate_from_the_tier(self):
        self.start()
        self.assertFalse(self.verify().json()["flag_urgent"])
        self.put(report("Critical | Yes"))
        self.assertTrue(self.verify().json()["flag_urgent"])
        self.assertEqual(self.put(report(ZERO, reference="OTHER"), 1).status_code, 422)
        self.assertTrue(self.verify().json()["flag_urgent"])
        self.put(report(ZERO), 1)
        self.assertFalse(self.verify().json()["flag_urgent"])
        self.model.invoke.assert_called_once()

    def test_hold_and_flag_revisions_are_independent(self):
        self.start()
        self.put(report(ONE))
        result = self.api.put(holds.URL, params={"revision": 1, "version": 0}, headers=self.headers,
                              content=holds.register(holds.FRIDAY)).json()
        self.assertEqual(result["draft"]["counted_days"][-1], "2026-12-16")
        self.assertEqual(self.get().json()["hold_version"], 1)
        self.assertEqual(self.put(report(ZERO), 1).json()["hold_version"], 1)
        self.assertEqual(self.read().json()["draft"], result["draft"])
        self.model.invoke.assert_called_once()
