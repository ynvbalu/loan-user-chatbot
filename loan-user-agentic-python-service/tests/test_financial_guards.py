import unittest
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage

from evaluation import financial_validation as validation
from evaluation.financial_guards import guard
from src.rag.financial_clauses import mark_dependencies


def hit(anchor, text, parents=(), **fields):
    citation = dict(source_id="example", edition="10", authority="regulation",
                    anchor=anchor, parent_anchors=parents, heading="Contact 212-555-0168")
    citation.update(fields)
    return dict(citation=citation, text=text)


def mark(hits, catalog):
    mark_dependencies(hits, (dict(h["citation"], text=h["text"]) for h in catalog))


class FinancialGuardTests(unittest.TestCase):
    def setUp(self):
        self.listing = [hit("x", "Eligible owners include:"),
                        hit("y", "a trustee; or", ["x"]),
                        hit("z", "a beneficiary.", ["x"])]

    def classify(self, question, hits):
        model = Mock()
        model.invoke.return_value = AIMessage(content='{"parts":[["E1"]]}')
        return validation.classify(question, hits, model, Mock())

    def test_last_item_alone_needs_parent_even_when_separator_outside_top_five(self):
        hits = self.listing[::-2]
        mark(hits, self.listing)
        self.assertEqual(self.classify("Who qualifies?", hits), ("supported", [0, 1]))
        self.assertEqual(guard("Who qualifies?", hits[:1], [0]), ("abstain", []))

    def test_unrelated_and_split_parents_fail_closed(self):
        for fields in (dict(edition="9"), dict(source_id="other"),
                       dict(authority="official_interpretation"), dict(parent_anchors=["p"]), {}):
            with self.subTest(fields=fields):
                hits = [self.listing[1], hit("x", "Other:", **fields)]
                mark(hits, self.listing + hits[1:])
                self.assertEqual(guard("Who qualifies?", hits, [0]), ("abstain", []))

    def test_contextual_heading_does_not_become_evidence(self):
        hits = [hit("p", "Definitions:"), hit("q", "An owner holds title.", ["p"])]
        mark(hits, hits)
        self.assertEqual(guard("Who holds title?", hits, [1]), ("supported", [1]))

    def test_contacts_require_selected_body_values(self):
        hits = [hit("a", "Telephone service on 2025-10-01. Account 2125550168. Fax 212-555-0111."),
                hit("b", "Call us at +1 (212) 555-0145."),
                hit("c", "Write to help@example.org.")]
        for question in ("What number can I dial?", "Give the office phone number.",
                         "Which telephone number is published?", "What is their e-mail address?"):
            with self.subTest(question=question):
                self.assertEqual(self.classify(question, hits), ("abstain", []))
        for question in ("When is telephone service available?", "When is the hotline available?",
                         "Do account numbers change when I call?"):
            with self.subTest(question=question):
                self.assertEqual(guard(question, hits, [0]), ("supported", [0]))
        question = "Provide the phone number and email address."
        self.assertEqual(guard(question, hits, [1]), ("abstain", []))
        self.assertEqual(guard(question, hits, [1, 2]), ("supported", [1, 2]))

    def test_plural_request_without_contact_values(self):
        result = guard("What are the service desk phone numbers?", [hit("x", "No contact listed.")], [0])
        self.assertEqual(result, ("abstain", []))

    def test_unrelated_contact_is_insufficient(self):
        result = guard("What is the service desk phone number?",
                       [hit("x", "Reception only. Call 212-555-0100.")], [0])
        self.assertEqual(result, ("abstain", []))

    def test_plural_variants_require_the_requested_value_in_the_selection(self):
        for question in ("List the backup regional centers’ direct phone numbers.",
                         "What email addresses do assigned personnel use for notices?",
                         "Which telephone numbers are published?", "Which numbers can I dial?",
                         "List the e-mail addresses.", "What are the callback numbers?"):
            with self.subTest(question=question):
                hits = [hit("x", "Call during office hours. No contact listed."),
                        hit("y", "Call 212-555-0100 or email help@example.org.")]
                self.assertEqual(self.classify(question, hits), ("abstain", []))

    def test_contact_cannot_be_borrowed_from_a_different_recipient(self):
        for question, text in (
            ("What is the phone number for the service desk?",
             "Service desk closed. Reception phone: 212-555-0100."),
            ("What number should I call for the service desk?", "Reception: call 212-555-0100."),
            ("For the service desk, which email addresses are listed?", "Reception email: info@example.org."),
            ("What is the number to call the service desk?", "Reception: call 212-555-0100."),
            ("What phone number can I use to reach the service desk?", "Reception: call 212-555-0100."),
            ("List the service desk phone numbers for short closures.", "Short closures: call 212-555-0100."),
            ("What is the service desk email address?",
             "Service desk unavailable, email reception at reception@example.org."),
            ("What is the assigned representative’s individual telephone number?",
             "Assigned representative unavailable. General switchboard: call 212-555-0100."),
            ("Give the acting officer's personal callback number.", "Office phone: 212-555-0100."),
            ("What email addresses do assigned personnel use for notices?", "Reception: info@example.org."),
            ("What is the service desk phone number?", "Service desk fax: 212-555-0100."),
        ):
            with self.subTest(question=question, text=text):
                self.assertEqual(self.classify(question, [hit("x", text)]), ("abstain", []))

    def test_explicit_contact_links_are_supported(self):
        for question, text in (
            ("What is the service desk phone number?", "Service Desk: call 212-555-0100."),
            ("What is the telephone number for the service desk?", "Call the service desk at (212) 555-0100."),
            ("What number should I call for the service desk?", "The service desk can be reached at 212-555-0100."),
            ("For the service desk, which email addresses are listed?", "Service desk email: desk@example.org."),
            ("List the service desk phone numbers.", "Service desk phone numbers: 212-555-0100, 212-555-0101."),
            ("What are the service desk's e-mail addresses?", "Service desk: desk@example.org, help@example.org."),
            ("What email address does the support team use?", "Support team email: help@example.org."),
            ("What are the numbers I can dial?", "Call 212-555-0100 or dial 212-555-0101."),
            ("Which phone numbers are published?", "Phone numbers: +1 (212) 555-0101, 212-555-0102."),
            ("Which telephone numbers are published?", "Tel. 212-555-0100."),
            ("List the e-mail addresses.", "Email: a@example.org, b@example.org."),
        ):
            with self.subTest(question=question):
                self.assertEqual(self.classify(question, [hit("x", text)]), ("supported", [0]))

    def test_independent_contact_questions_with_forced_selections(self):
        # Use the I11–I14 wording with synthetic examples of both outcomes.
        unrelated = hit("a", "Reception: call 212-555-0100 or email info@example.org.")
        for question, text in (
            ("List the backup regional centers' direct phone numbers for short office closures.",
             "Backup regional centers’ direct phone numbers: 212-555-0101, 212-555-0102."),
            ("What email addresses do assigned personnel use for receiving notices of error?",
             "Assigned personnel: help@example.org, support@example.org."),
            ("I need the acting Loan Administration Officer's personal callback number during a "
             "planned absence. Exclude the Loan Guaranty office line.",
             "Acting Loan Administration Officer’s personal callback number: 212-555-0101."),
            ("What is the assigned representative's individual telephone number, excluding any "
             "general servicer switchboard?",
             "The assigned representative’s individual telephone number is 212-555-0102."),
        ):
            with self.subTest(question=question):
                hits = [unrelated, hit("b", text)]
                self.assertEqual(guard(question, hits, [0]), ("abstain", []))
                self.assertEqual(guard(question, hits, [1]), ("supported", [1]))

    def test_two_contacts_in_one_passage_must_belong_to_the_right_parties(self):
        same = "Give the service desk phone number and email address."
        separate = "Give the phone number for the service desk and the email address for reception."
        for question, text, supported in (
            (same, "Service desk: phone 212-555-0100, email help@example.org.", True),
            (same, "Service desk: email help@example.org or call 212-555-0100.", True),
            (same, "Service desk: phone 212-555-0100, reception email info@example.org.", False),
            (separate, "Service desk: phone 212-555-0100, reception email info@example.org.", True),
            (separate, "Reception: phone 212-555-0100, service desk email help@example.org.", False),
        ):
            with self.subTest(question=question, text=text):
                expected = ("supported", [0]) if supported else ("abstain", [])
                self.assertEqual(self.classify(question, [hit("x", text)]), expected)

    def test_each_requested_contact_must_survive_review(self):
        hits = [hit("a", "Service desk phone: 212-555-0100."), hit("b", "Reception: info@example.org."),
                hit("c", "Email the service desk at help@example.org.")]
        for question in ("Give the service desk phone number and email address.",
                         "List the service desk phone numbers and email addresses.",
                         "Give the phone number and email address for the service desk."):
            with self.subTest(question=question):
                self.assertEqual(guard(question, hits, [0, 2]), ("supported", [0, 2]))
                self.assertEqual(guard(question, hits, [0, 1]), ("abstain", []))
                with patch.object(validation, "review", return_value=[0, 1]):
                    self.assertEqual(validation.review_selection(question, hits, [0, 1, 2], Mock()),
                                     ("abstain", []))

    def assert_contact(self, question, text, supported):
        hits = [hit("x", text)]
        expected = ("supported", [0]) if supported else ("abstain", [])
        with self.subTest(question=question, text=text):
            self.assertEqual(self.classify(question, hits), expected)
            with patch.object(validation, "review", return_value=[0]):
                self.assertEqual(validation.review_selection(question, hits, [0], Mock()), expected)

    def test_reach_phrasings_preserve_the_recipient(self):
        for question in ("What phone number can I reach the service desk at?",
                         "Which phone number reaches the service desk?",
                         "Which number reaches the service desk?",
                         "What is the phone no. for the service desk?",
                         "Which telephone numbers are for the service desk?",
                         "What number should I dial to reach the service desk?",
                         "Which phone numbers can we use to contact the service desk?"):
            self.assert_contact(question, "Reception only. Call 212-555-0100.", False)
            self.assert_contact(question, "Service desk: 212-555-0101.", True)
        self.assert_contact("What email address should I use for the service desk?",
                            "Reception: info@example.org.", False)

    def test_non_phone_values_cannot_supply_named_or_generic_numbers(self):
        for question in ("What is the service desk phone number?", "What is the phone number?"):
            for value in ("2125550100@example.org", "2125550100+info@example.org",
                          "212-555-0100 (fax only)", "2125550100 (account ID)",
                          "212-555-0100 — facsimile", "2125550100 (loan number)", "212-555-0100, fax only"):
                self.assert_contact(question, f"Service desk: {value}.", False)
                self.assert_contact(question, f"Service desk phone: {value}.", False)
        self.assert_contact("Which service desk phone number?", "Service desk: 2125550100.", False)
        self.assert_contact("Which service desk phone number?", "Service desk phone: 2125550100.", True)
        self.assert_contact("Which service desk phone number?", "Fax the service desk at 212-555-0100.", False)
        self.assert_contact("Which service desk phone number?", "Fax only: service desk 212-555-0100.", False)
        self.assert_contact("Which service desk phone number?", "Fax-only: service desk 212-555-0100.", False)
        self.assert_contact("Which service desk phone number?",
                            "Service desk: 212-555-0100, fax: 212-555-0101.", True)
        self.assert_contact("What is the service desk email address?", "Service desk: 2125550100@example.org.", True)

    def test_each_named_recipient_needs_selected_evidence(self):
        hits = [hit("a", "Reception: call 212-555-0100."), hit("b", "Service desk: 212-555-0101.")]
        for question in ("What are the phone numbers for reception and the service desk?",
                         "What are the telephone nos. of reception and the service desk?",
                         "What are the phone numbers for reception and for the service desk?",
                         "Give the reception and service desk phone numbers.",
                         "For reception and the service desk, list the telephone numbers."):
            with self.subTest(question=question):
                self.assertEqual(guard(question, hits, [0, 1]), ("supported", [0, 1]))
                for remaining in ([0], [1]):
                    self.assertEqual(guard(question, hits, remaining), ("abstain", []))
                    with patch.object(validation, "review", return_value=remaining):
                        self.assertEqual(validation.review_selection(question, hits, [0, 1], Mock()),
                                         ("abstain", []))

    def test_clauses_keep_separate_contacts(self):
        for separator in (". ", "; ", " and "):
            question = f"For the service desk, list the phone number{separator}For reception, list the email address."
            self.assert_contact(question, "Service desk: 212-555-0100, email desk@example.org.", False)
            self.assert_contact(question, "Service desk: 212-555-0100. Reception: info@example.org.", True)
        question = "Give the email addresses for reception, the service desk and the branch."
        self.assert_contact(question, "Reception: a@example.org. Branch: b@example.org.", False)
        self.assert_contact(question, "Reception: a@example.org. Service desk: c@example.org. Branch: b@example.org.", True)
        question = "Give the phone numbers for reception and the service desk, and the email address for billing."
        partial = "Reception: 212-555-0100. Billing: b@example.org."
        self.assert_contact(question, partial, False)
        self.assert_contact(question, partial + " Service desk: 212-555-0101.", True)

    def test_adjacent_types_with_distinct_recipients(self):
        for question in ("What is the service desk phone number and the email address for reception?",
                         "Give the phone number for the service desk and the email address for reception."):
            self.assert_contact(question, "Service desk: 212-555-0100, email desk@example.org.", False)
            self.assert_contact(question, "Service desk: 212-555-0100. Reception: info@example.org.", True)
        question = "Give the phone numbers and email addresses for the service desk and reception."
        partial = "Service desk: 212-555-0100, desk@example.org. Reception: 212-555-0101."
        self.assert_contact(question, partial, False)
        self.assert_contact(question, partial + " Reception: info@example.org.", True)

    def test_review_cannot_remove_required_support(self):
        mark(self.listing, self.listing)
        with patch.object(validation, "review", return_value=[1]):
            self.assertEqual(validation.review_selection("Who?", self.listing, [0, 1], Mock()),
                             ("supported", [0, 1]))
            hits = [hit("i", "desk@example.com"), hit("j", "Email our desk.")]
            self.assertEqual(validation.review_selection("Which email address?", hits, [0, 1], Mock()),
                             ("abstain", []))
