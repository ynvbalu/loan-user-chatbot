"""Fictional applications with simulated model boundaries and real training policies."""
from decimal import Decimal

import test_application_flags as flags
from test_application_exceptions import ExceptionFixture
from test_application_extraction import fact
from src.core import memory
from src.review.clarification import ClarificationState
from src.review.policy_retrieval import retrieve
from src.review.referral import referral_for, select_role

CRITICAL = "Critical | Yes\nOpen count | 0"


class ReferralTests(ExceptionFixture):
    def start(self, amount="USD 100,000"):
        self.ready(amount=amount)
        return self.review().json()["draft"]

    def put(self, *rows, version=0, revision=1):
        r = self.api.put(flags.URL, params={"revision": revision, "version": version},
                         headers=self.headers, content=flags.report(*rows))
        self.assertEqual(r.status_code, 200)
        return r.json()

    def get(self):
        r = self.api.get(flags.URL, headers=self.headers, params={"revision": 1})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_inclusive_limits_with_cents_and_all_tier_floors(self):
        _, rules = retrieve(self.library, "AUTH-007", "2026-12-12", sections=("1", "2", "3"))
        officer, senior, manager, committee = "Loan officer", "Senior loan officer", "Credit manager", "Credit committee"
        for value, standard, elevated in (
            ("0.01", officer, senior), ("100000", officer, senior),
            ("100000.01", senior, senior), ("350000", senior, senior),
            ("350000.01", manager, manager), ("750000", manager, manager),
            ("750000.01", committee, committee), ("999999999999999.99", committee, committee),
        ):
            for tier, role in (("Standard", standard), ("Elevated", elevated), ("High", committee)):
                with self.subTest(value=value, tier=tier):
                    self.assertEqual(select_role(Decimal(value), tier, rules[0]).role, role)

    def test_p01_p02_p05_replace_and_recover_without_another_call(self):
        original = self.start()
        missing = self.put("Open count | 0")
        self.assertEqual(missing["referral"], "tier_required")
        standard = self.put(flags.ZERO, version=1)["referral"]
        self.assertEqual((standard["role"], standard["basis"]), ("Loan officer", "both"))
        result = self.put(flags.ONE, "F-1 | Open", version=2)
        r = result["referral"]
        self.assertEqual((r["amount"], r["currency"], r["amount_page"], r["currency_page"]),
                         ("100,000.00", "USD", 1, 1))
        self.assertEqual((r["role"], r["basis"], r["tier"]), ("Senior loan officer", "tier", "Elevated"))
        self.assertEqual(r["edition"]["document_id"], "AUTH-007")
        self.assertEqual([(x["section"], x["page"]) for x in r["clauses"]], [("1", 2), ("2", 3), ("3", 3)])
        self.assertEqual(self.get()["referral"], r)
        self.assertEqual(self.put(flags.ONE, "F-1 | Open", version=2)["referral"], r)
        self.assertEqual(self.put(flags.ONE, "F-1 | Closed", version=3)["referral"], "tier_required")
        self.assertEqual(self.read().json()["draft"], original)
        self.assertEqual(result["model_calls"], 0)
        self.model.invoke.assert_called_once()

    def test_p03_amount_controls_above_senior_limit(self):
        self.start("USD 350,001")
        r = self.put(flags.ONE)["referral"]
        self.assertEqual((r["tier_role"], r["amount_role"], r["role"], r["basis"]),
                         ("Senior loan officer", "Credit manager", "Credit manager", "amount"))

    def test_p04_high_overrides_an_officer_amount(self):
        self.start("USD 40,000")
        self.assertEqual(self.put("Critical | Yes")["referral"], "tier_required")
        r = self.put(CRITICAL, version=1)["referral"]
        self.assertEqual((r["role"], r["basis"], r["amount_role"]), ("Credit committee", "tier", "Loan officer"))

    def test_non_usd_never_converted_even_for_a_high_tier(self):
        self.start("CAD 100,000")
        result = self.put(CRITICAL)
        self.assertTrue(result["assessments"][0]["urgent"])
        self.assertEqual(result["referral"], "usd_required")

    def with_currency_choice(self, index):
        self.prepare(amount="CAD 48,000", extra=(fact("amount", "USD 48,000", page=2),))
        change = dict(revision=1, key="currency", action="select", evidence_index=index)
        self.assertEqual(self.answer(change).status_code, 200)
        self.assertEqual(self.check(2).status_code, 200)
        self.choice = dict(action="check_documents", missing=[], supporting_rule="all_required")
        self.assertEqual(self.review(2).status_code, 200)
        return self.put(flags.ZERO, revision=2)["referral"]

    def test_equal_amounts_use_the_confirmed_currency_page(self):
        result = self.with_currency_choice(1)
        self.assertEqual((result["amount_page"], result["currency_page"], result["role"]),
                         (2, 2, "Loan officer"))

    def test_equal_amounts_do_not_replace_a_cad_choice_with_usd(self):
        self.assertEqual(self.with_currency_choice(0), "usd_required")

    def test_malformed_matrix_preserves_critical_status_on_save_and_recovery(self):
        draft = self.start()
        matrix = self.rules.return_value["active"]["AUTH-007@1.0"]
        matrix["sections"][0]["text"] = None
        saved = self.put(CRITICAL)
        matrix["sections"] = None
        for result in (saved, self.get()):
            self.assertEqual(result["referral"], "matrix_unverified")
            self.assertTrue(result["assessments"][-1]["urgent"])
            self.assertEqual(result["assessments"][-1]["tier"], "High")
        self.assertEqual(self.read().json()["draft"], draft)

    def test_amount_selection_uses_current_application_page_and_resets_on_reopen(self):
        self.prepare(extra=(fact("amount", "USD 750,000.01", page=2),))
        self.assertEqual(self.check().status_code, 422)
        change = dict(revision=1, key="amount", action="select", evidence_index=1)
        self.assertEqual(self.answer(change).status_code, 200)
        self.assertEqual(self.check(2).status_code, 200)
        self.choice = dict(action="check_documents", missing=[], supporting_rule="all_required")
        self.assertEqual(self.review(2).status_code, 200)
        r = self.put(flags.ZERO, revision=2)["referral"]
        self.assertEqual((r["amount"], r["amount_page"], r["role"]), ("750,000.01", 2, "Credit committee"))
        self.assertEqual(self.answer(dict(revision=2, key="amount", action="reopen")).status_code, 200)
        self.assertEqual(self.api.get(flags.URL, headers=self.headers, params={"revision": 2}).status_code, 409)

    def test_matrix_drift_and_coverage_gaps_leave_tier_and_calendar_intact(self):
        draft = self.start()
        result = self.put(CRITICAL)
        rules = self.rules.return_value["active"]["AUTH-007@1.0"]
        for field, altered in (("effective_from", "2026-12-13"), ("review_due", "2026-12-12")):
            original = rules[field]
            rules[field] = altered
            self.assertEqual(self.get()["referral"], "matrix_unverified")
            rules[field] = original
        self.assertEqual(self.get()["referral"], result["referral"])
        rule = rules["sections"][0]
        rule["text"] = rule["text"].replace("100,000", "120,000")
        for changed in (self.get(), self.put(CRITICAL), self.put(flags.ONE, version=1)):
            self.assertEqual(changed["referral"], "matrix_unverified")
            self.assertIsNotNone(changed["assessments"][-1]["tier"])
        self.assertEqual(self.read().json()["draft"], draft)
        self.model.invoke.assert_called_once()

    def test_unverified_or_nonpositive_amount_never_suggests_a_role(self):
        self.start()
        receipt = memory.conversation(self.session).review_receipt(self.key)
        source = receipt.result
        intake = ClarificationState().view(source)
        for raw in ("0.00", "-1.00", "USD 100,000", "100,000.001"):
            fields = tuple(f.model_copy(update={"evidence": (f.evidence[0].model_copy(update={"value": raw}),)})
                           if f.key == "amount" else f for f in source.fields)
            altered = source.model_copy(update={"fields": fields})
            self.assertEqual(referral_for(self.library, altered, intake, "2026-12-12", "Standard"), "amount_required")
