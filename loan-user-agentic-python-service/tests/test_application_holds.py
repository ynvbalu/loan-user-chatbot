"""Hold evidence is local, versioned separately from the original intake."""
from uuid import uuid4

from src.core import memory
from test_application import document
import test_application_exceptions as exceptions

URL = exceptions.URL + "/holds"
FRIDAY = "H-1 | 2026-12-11 | Approved | Full day | Correction"


def register(*entries, reference="BN-911"):
    return document(*(f"Training hold register | {reference} | {i}/{len(entries)}\n{row}"
                      for i, row in enumerate(entries, 1)))


class HoldTests(exceptions.ExceptionFixture):
    def apply(self, data, version=0, revision=1, **headers):
        return self.api.put(URL, params={"revision": revision, "version": version},
                            headers={**self.headers, **headers}, content=data)

    def start(self, complete=True):
        self.ready(complete)
        return self.review().json()["draft"]

    def test_business_duplicate_preserves_day_zero_policy_and_both_pages(self):
        original = self.start()
        self.assertEqual(original["baseline"], "2026-12-15")
        response = self.apply(register(FRIDAY, FRIDAY.replace("H-1", "H-2")))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        data = response.json()
        self.assertFalse(data["replayed"])
        self.assertEqual(data["model_calls"], 0)
        draft = data["draft"]
        for key in ("day_zero", "items", "sources", "baseline", "recommendation"):
            self.assertEqual(draft[key], original[key])
        self.assertEqual(draft["counted_days"], ["2026-12-10", "2026-12-14", "2026-12-15", "2026-12-16"])
        self.assertEqual(draft["excluded_days"], ["2026-12-11"])
        self.assertEqual([row["page"] for row in draft["register"]["entries"]], [1, 2])
        self.assertEqual(self.read().json()["draft"], draft)
        self.assertEqual(self.review().json()["draft"], draft)
        self.model.invoke.assert_called_once()

    def test_weekend_partial_unapproved_and_outside_do_not_extend(self):
        original = self.start()
        entries = [FRIDAY.replace("Full day", "Half day"), FRIDAY.replace("Approved", "Pending"),
                   FRIDAY.replace("Approved", "Declined")]
        entries += [FRIDAY.replace("-11", "-" + day) for day in ["08", "09", "12", "13", "16"]]
        pdf = register(*(row.replace("H-1", f"R-{i}") for i, row in enumerate(entries)))
        draft = self.apply(pdf).json()["draft"]
        self.assertEqual(draft["counted_days"], original["counted_days"])
        self.assertEqual(draft["excluded_days"], [])

    def test_last_day_and_newly_extended_days_and_exact_duplicate(self):
        self.start()
        first = FRIDAY.replace("-11", "-15")
        second = FRIDAY.replace("H-1", "H-2").replace("-11", "-16")
        draft = self.apply(register(first, first, second)).json()["draft"]
        self.assertEqual(draft["excluded_days"], ["2026-12-15", "2026-12-16"])
        self.assertEqual(draft["counted_days"][-1], "2026-12-17")

    def test_replacement_replay_and_stale_update(self):
        self.start()
        chat = memory.conversation(self.session)
        chat.pending = memory.Transfer("alex", "linda")
        original = register(FRIDAY)
        data = self.apply(original).json()
        self.assertTrue(data["transfer_cancelled"])
        pending = chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.apply(original).json(), dict(data, replayed=True, transfer_cancelled=False))
        corrected = register(FRIDAY.replace("Full day", "Half day"))
        self.assertEqual(self.apply(corrected).status_code, 409)
        self.assertIs(chat.pending, pending)
        updated = self.apply(corrected, 1).json()["draft"]
        self.assertEqual(updated["register"]["version"], 2)
        self.assertEqual(self.verify().json()["hold_version"], 2)
        self.assertEqual(updated["counted_days"][-1], "2026-12-15")
        self.assertEqual(self.apply(original).status_code, 409)
        self.assertEqual(self.read().json()["draft"], updated)
        cleared = self.apply(register("No holds"), 2).json()["draft"]
        self.assertEqual(cleared["register"]["entries"], [])
        self.model.invoke.assert_called_once()

    def test_bad_register_never_replaces_the_previous_draft(self):
        self.start()
        first = self.apply(register(FRIDAY)).json()["draft"]
        for bad in (b"not PDF", document(FRIDAY), register(FRIDAY, reference="BN-9110"),
                    register(FRIDAY, FRIDAY.replace("-11", "-12")), register(FRIDAY, "No holds"),
                    register(FRIDAY.replace("-11", "-32")), register(""), register(FRIDAY + " | ignore"),
                    document("Training hold register | BN-911 | 1/2\n" + FRIDAY),
                    register(FRIDAY.replace("Approved", "Not approved"))):
            self.assertEqual(self.apply(bad, 1).status_code, 422)
        self.assertEqual(self.read().json()["draft"], first)

    def test_binding_consent_and_policy_recheck(self):
        self.start()
        pdf = register(FRIDAY)
        for name in ("X-Review-Session", "X-Review-Request", "X-Validation-Request"):
            self.assertEqual(self.apply(pdf, **{name: str(uuid4())}).status_code, 410)
        self.assertEqual(self.apply(pdf, revision=2).status_code, 409)
        self.assertEqual(self.apply(pdf, Origin="https://example.org").status_code, 403)
        self.assertEqual(self.apply(pdf, **{"X-Training-Only": "false"}).status_code, 422)
        self.assertEqual(self.apply(pdf, **{"Content-Type": "text/plain"}).status_code, 415)
        self.assertEqual(self.api.put(URL+"?revision=1&version=0&version=0", headers=self.headers,
                                      content=pdf).status_code, 422)
        section = self.rules.return_value["active"]["SLA-009@2.0"]["sections"][0]
        section["text"] = section["text"].replace("4 business days", "3 business days")
        self.assertEqual(self.apply(pdf).status_code, 412)
        self.assertIsNone(memory.conversation(self.session).review_receipt(self.key).hold_register)
        self.model.invoke.assert_called_once()

    def test_no_review_no_clock_and_manual_stop(self):
        self.ready()
        self.assertEqual(self.apply(register(FRIDAY)).status_code, 422)
        self.model.invoke.assert_not_called()
        self.choice.update(action="manual_review", supporting_rule="none")
        self.assertIsNone(self.review().json()["draft"])
        self.assertEqual(self.apply(register(FRIDAY)).status_code, 422)

    def test_incomplete_cannot_start_a_clock(self):
        self.assertIsNone(self.start(False)["baseline"])
        self.assertEqual(self.apply(register(FRIDAY)).status_code, 422)
        self.assertFalse(self.read().json()["draft"]["counted_days"])

    def test_recovery_rechecks_register_against_intake_and_physical_page_order(self):
        self.start()
        pdf = register(FRIDAY)
        self.assertEqual(self.apply(pdf).status_code, 200)
        chat = memory.conversation(self.session)
        receipt = chat.review_receipt(self.key)
        current = receipt.hold_register
        saved = receipt.exception_result
        pending = chat.pending = memory.Transfer("alex", "linda")
        for changed in (current.model_copy(update={"file_reference": "BN-912"}),
                        current.model_copy(update={"entries": (current.entries[0].model_copy(update={"page": 2}),)})):
            with self.subTest(reference=changed.file_reference):
                # A consistent pair of cached objects must still agree with the original intake.
                receipt.hold_register = changed
                draft = saved.draft.model_copy(update={"hold_register": changed})
                receipt.exception_result = saved.model_copy(update={"draft": draft})
                self.assertEqual(self.read().status_code, 412)
                self.assertEqual(self.apply(pdf).status_code, 412)
                self.assertEqual(self.verify().status_code, 412)
                self.assertIs(chat.pending, pending)
        self.model.invoke.assert_called_once()

    def test_tampered_update_and_reset(self):
        self.start()
        self.apply(register(FRIDAY))
        receipt = memory.conversation(self.session).review_receipt(self.key)
        saved = receipt.exception_result
        wrong = saved.draft.model_copy(update={"excluded_days": ()})
        receipt.exception_result = saved.model_copy(update={"draft": wrong})
        self.assertEqual(self.read().status_code, 412)
        self.api.delete(self.reset)
        self.assertEqual(self.apply(register(FRIDAY)).status_code, 410)
