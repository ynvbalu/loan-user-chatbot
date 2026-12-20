"""A provider reply cannot supply source metadata or cite a passage it never saw."""

import json
import unittest

from src.rag.citations import numbered_lines, resolve


class CitationTests(unittest.TestCase):
    def setUp(self):
        passage = {
            "document_id": "RULE-001", "title": "Training rules", "path": "guide.pdf",
            "version": "2.0", "section": "3", "heading": "Time limits", "page": 4,
            "chunk_id": "abc", "text": "A request expires\n after 5 minutes. Other text.",
        }
        self.evidence = {
            "E1": passage,
            "E2": dict(passage, chunk_id="def", page=None, path="guide.md", text="Check the record first."),
        }
        self.claim = {"statement": "Requests expire after 5 minutes.", "source": "E1",
                      "quote": "A request expires after 5 minutes."}

    def check_claims(self, *claims):
        return resolve(json.dumps({"claims": claims}), self.evidence)

    def check_lines(self, *claims, outcome="answer"):
        return resolve(json.dumps({"outcome": outcome, "claims": claims}), self.evidence, use_lines=True)

    def test_v4_resolves_contiguous_source_lines_in_claim_order(self):
        table = "Team | Limit | Example\r\n\r\nArchive | 17 | 8"
        self.evidence["E2"]["text"] = f"Read the table.\r\n{table}\r\nOther text."
        self.assertEqual(numbered_lines(table), [
            {"line": 1, "text": "Team | Limit | Example"}, {"line": 2, "text": ""},
            {"line": 3, "text": "Archive | 17 | 8"},
        ])
        result = self.check_lines(
            {"source": "E2", "first_line": 2, "last_line": 4, "statement": "Archive has a limit of 17."},
            {"source": "E1", "first_line": 1, "last_line": 2, "statement": "Requests expire after 5 minutes."},
        )
        self.assertEqual(result["answer"], "Archive has a limit of 17. [1] Requests expire after 5 minutes. [2]")
        md, pdf = result["citations"]
        self.assertEqual((md["quote"], md["chunk_id"], md["page"]), (table, "def", None))
        self.assertEqual((pdf["quote"], pdf["page"]), (self.evidence["E1"]["text"], 4))

    def test_v4_never_uses_line_numbers_other_lines_or_other_claims_as_support(self):
        self.evidence["E2"]["text"] = "One review takes 14 days.\nAllow 8 hours for notice."
        valid = {"source": "E1", "first_line": 1, "last_line": 2, "statement": "Expires after 5 minutes."}
        for n in (1, 8, 5, 140):
            with self.subTest(n=n):
                result = self.check_lines(valid, {
                    "source": "E2", "first_line": 1, "last_line": 1, "statement": f"A review takes {n} days."
                })
                self.assertEqual(result["failure_detail"], "unsupported_number")
                self.assertEqual(result["citations"], [])
                self.assertNotIn(valid["statement"], result["answer"])

    def test_v4_rejects_forged_fields_invalid_ranges_and_legacy_quotes(self):
        claim = {"source": "E2", "first_line": 1, "last_line": 1, "statement": "Check the record first."}
        for change in ({"source": "E4"}, {"source": "E6"}, {"quote": "Check the record first."},
                       {"page": 1}, {"statement": "See [2]."}, {"statement": "See https://example.invalid"},
                       {"first_line": False}, {"last_line": 1.0}, {"last_line": "1"}, {"first_line": 0},
                       {"first_line": -1}, {"first_line": 2}, {"last_line": 2}):
            with self.subTest(change=change):
                result = self.check_lines(claim, dict(claim, **change))
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertEqual(result["citations"], [])
        self.assertEqual(self.check_lines(self.claim)["reason"], "invalid_response")
        self.assertEqual(self.check_lines(*([claim] * 6))["reason"], "invalid_response")
        self.assertEqual(self.check_claims(claim)["reason"], "invalid_response")

    def test_v4_quote_length_bounds_apply_after_resolving_lines(self):
        claim = {"source": "E2", "first_line": 1, "last_line": 1, "statement": "Check the record."}
        for size in (11, 12, 900, 901):
            self.evidence["E2"]["text"] = "x" * size
            result = self.check_lines(claim)
            if 12 <= size <= 900:
                self.assertEqual(result["citations"][0]["quote"], "x" * size)
            else:
                self.assertEqual(result["failure_detail"], "invalid_line_range")

    def test_v4_outcome_and_claim_count_must_agree(self):
        self.assertEqual(self.check_lines(outcome="clarify")["reason"], "ambiguous_question")
        self.assertEqual(self.check_lines(outcome="insufficient")["reason"], "missing_support")
        self.assertEqual(self.check_lines()["reason"], "invalid_response")
        claim = {"source": "E2", "first_line": 1, "last_line": 1, "statement": "Check the record."}
        for outcome in ("clarify", "insufficient", "unverified"):
            self.assertEqual(self.check_lines(claim, outcome=outcome)["reason"], "invalid_response")
        for raw in ('{"outcome":"clarify","claims":[],"claims":[]}',
                    '{"outcome":"clarify","claims":[],"message":"untrusted"}',
                    '{"outcome":"answer","claims":[{"source":"E1","first_line":1,"last_line":1,'
                    '"first_line":2,"statement":"untrusted"}]}'):
            result = resolve(raw, self.evidence, use_lines=True)
            self.assertEqual(result["reason"], "invalid_response")
            self.assertNotIn("untrusted", json.dumps(result))

    def test_numbered_claims_resolve_to_local_pdf_and_markdown(self):
        first = {"statement": "Check first.", "source": "E2", "quote": "Check the record first."}
        result = self.check_claims(first, self.claim)
        self.assertEqual(result["answer"], "Check first. [1] Requests expire after 5 minutes. [2]")
        md, pdf = result["citations"]
        self.assertIsNone(md["page"])
        self.assertEqual(md["chunk_id"], "def")
        self.assertEqual(pdf["reference"], 2)
        self.assertEqual(pdf["title"], "Training rules")
        self.assertEqual(pdf["page"], 4)
        self.assertEqual(pdf["version"], "2.0")
        self.assertNotIn("Other text", json.dumps(result))

    def test_bad_claim_rejects_entire_draft(self):
        for change in ({"source": "E3"}, {"source": "E2"}, {"quote": "Invented quote"},
                       {"quote": "A"}, {"quote": " " * 15}, {"page": 99}, {"source": 1},
                       {"statement": "See [9]"}, {"statement": "See section 4."},
                       {"statement": "See FAKE-333"}, {"statement": "It takes 55 minutes."},
                       {"statement": "Go to https://example.invalid"}):
            with self.subTest(change=change):
                result = self.check_claims(self.claim, dict(self.claim, **change))
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertEqual(result["citations"], [])
                self.assertNotIn(self.claim["statement"], result["answer"])

    def test_untrusted_or_malformed_reply_is_never_echoed(self):
        for raw in ("private", '{"claims":[],"claims":[]}', '["private"]', None,
                    '{"claims":[],"answer":"private"}', '{"claims":null}', "x" * 16001):
            result = resolve(raw, self.evidence)
            self.assertEqual(result["reason"], "invalid_response")
            self.assertNotIn("private", json.dumps(result))
        self.assertEqual(self.check_claims(*([self.claim] * 6))["reason"], "invalid_response")

    def test_model_can_explicitly_abstain(self):
        self.assertEqual(self.check_claims()["reason"], "missing_support")
        self.assertEqual(self.check_claims()["failure_detail"], "empty_claims")

    def test_matching_quote_does_not_license_reversal_new_units_or_completed_actions(self):
        for quote, statement in (
            ("The owner must be out of office.", "The owner must be in office."),
            ("The source must be out of office.", "The destination must be out of office."),
            ("Transfer only if the source is away.", "Transfer unless the source is away."),
            ("Transfer unless the source is away.", "Transfer only if the source is away."),
            ("The mortgage interest rate is 4%.", "The APR is 4%."),
            ("Allow 5 business days for review.", "Allow 5 days for review."),
            ("Allow 5 days for review.", "Allow 5 business days for review."),
            ("The balance is -5 loans.", "The balance is 5 loans."),
            ("Chat cannot split a group.", "Chat can split a group."),
            ("Approval is required before transfer.", "Approval is required after transfer."),
            ("The check is optional.", "The check is mandatory."),
            ("Exclude closed files from the limit.", "Include closed files in the limit."),
            ("A request expires after 5 minutes.", "A request expires after 5 hours."),
            ("A request expires after 5 minutes.", "A request expires after -5 minutes."),
            ("An officer may accept only if on duty.", "An officer may always accept."),
            ("A handoff requires confirmation.", "I transferred the loans."),
            ("A handoff requires confirmation.", "I have completed the transfer."),
            ("A handoff requires confirmation.", "The transfer has been completed."),
            ("You must not reassign loans without confirmation.", "Reassign loans without confirmation."),
        ):
            with self.subTest(statement=statement):
                self.evidence["E2"]["text"] = quote
                result = self.check_claims(self.claim, dict(source="E2", statement=statement, quote=quote))
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertEqual(result["citations"], [])
                self.assertNotIn(statement, result["answer"])

    def test_exact_substring_cannot_drop_a_qualifier_or_part_of_a_number(self):
        for text, fragment in (
            ("You must not reassign loans without confirmation.", "reassign loans without confirmation."),
            ("You may transfer loans only if the source is away.", "You may transfer loans"),
            ("You may transfer loans if the source is away.", "You may transfer loans"),
            ("If the source is away, you may transfer loans.", "you may transfer loans."),
            ("Allow 15 minutes for review.", "5 minutes for review."),
            ("The limit is 30 loans.", "The limit is 3"),
        ):
            with self.subTest(fragment=fragment):
                self.evidence["E2"]["text"] = text
                result = self.check_claims(dict(source="E2", statement=fragment, quote=fragment))
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertFalse(result["citations"])
        self.evidence["E2"]["text"] = "You must not\nreassign loans without confirmation."
        self.assertFalse(self.check_lines(dict(source="E2", first_line=2, last_line=2,
                                               statement="Reassign loans without confirmation."))["citations"])

    def test_reversed_condition_is_rejected_for_lines_and_fields(self):
        from src.rag.evidence import Selection
        statement = "The new owner may be in office."
        text = "The new owner must be out of office."
        self.evidence["E2"]["text"] = text
        line = self.check_lines(dict(source="E2", first_line=1, last_line=1, statement=statement))
        field = resolve(json.dumps({"outcome": "answer", "claims": [
            {"id": "E2.1", "statement": statement}]}), self.evidence,
            selections={"E2.1": Selection("E2", text, (1, 1))})
        for result in (line, field):
            self.assertEqual(result["failure_detail"], "reversed_condition")
            self.assertFalse(result["citations"])

    def test_blank_draft_and_blank_claim_are_never_published(self):
        for draft in ("", "    ", "null", '{"claims": [{"statement":"   ","source":"E1","quote":"Check it first."}]}'):
            self.assertEqual(resolve(draft, self.evidence)["reason"], "invalid_response")

    def test_rejection_identifies_the_check_without_exposing_either_claim(self):
        for detail, change in (
            ("unknown_source", {"source": "E5"}),
            ("inline_reference", {"statement": "See [9] for private information."}),
            ("quote_mismatch", {"quote": "A request expires after 5 hours."}),
            ("unsupported_number", {"statement": "Requests expire after 50 minutes."}),
        ):
            with self.subTest(detail=detail):
                result = self.check_claims(self.claim, dict(self.claim, **change))
                self.assertEqual(result["reason"], "invalid_citation")
                self.assertEqual(result["failure_detail"], detail)
                self.assertEqual(result["citations"], [])
                self.assertNotIn(self.claim["statement"], json.dumps(result))
                self.assertNotIn(next(iter(change.values())), json.dumps(result))
