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
        self.assertEqual(guard("When is telephone service available?", hits, [0]), ("supported", [0]))
        question = "Provide the phone number and email address."
        self.assertEqual(guard(question, hits, [1]), ("abstain", []))
        self.assertEqual(guard(question, hits, [1, 2]), ("supported", [1, 2]))

    # Known gaps from PR #52. Remove expectedFailure when the guards are fixed.
    @unittest.expectedFailure
    def test_plural_request_without_contact_values(self):
        result = guard("What are the service desk phone numbers?", [hit("x", "No contact listed.")], [0])
        self.assertEqual(result, ("abstain", []))

    @unittest.expectedFailure
    def test_unrelated_contact_is_insufficient(self):
        result = guard("What is the service desk phone number?",
                       [hit("x", "Reception only. Call 212-555-0100.")], [0])
        self.assertEqual(result, ("abstain", []))

    def test_review_cannot_remove_required_support(self):
        mark(self.listing, self.listing)
        with patch.object(validation, "review", return_value=[1]):
            self.assertEqual(validation.review_selection("Who?", self.listing, [0, 1], Mock()),
                             ("supported", [0, 1]))
            hits = [hit("i", "desk@example.com"), hit("j", "Email our desk.")]
            self.assertEqual(validation.review_selection("Which email address?", hits, [0, 1], Mock()),
                             ("abstain", []))
