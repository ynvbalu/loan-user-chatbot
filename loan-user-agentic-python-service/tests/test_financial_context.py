"""Regression probes independent of the scored questions, editions and offsets."""
import json
import os
import unittest
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage

from src.rag.financial_clauses import select, mark_dependencies
from src.rag.financial_guards import guard
from src.rag.financial_evidence import classify


def rule(anchor, text, source="CFPB-2222.71", edition="2020-03-01", authority="regulation"):
    path = anchor.split("-")
    return dict(text=text, citation=dict(source_id=source, edition=edition, authority=authority,
                                       parent_anchors=["-".join(path[:i]) for i in range(1, len(path))],
                                       anchor=anchor))


def item(text, start, page=7, source="Handbook", edition="2019", anchor="5.1"):
    hit = rule(anchor, text, source, edition, "historical_manual")
    hit["citation"].update(start=start, page=page)
    return hit


def shortlist(question, hits):
    ranked = [dict(hit, rank=i) for i, hit in enumerate(hits, 1)]
    out = select(question, ranked)
    mark_dependencies(out, [dict(h["citation"], text=h["text"]) for h in ranked])
    return out


class ParagraphTests(unittest.TestCase):
    def setUp(self):
        self.noise = [rule(str(i), "Other text.") for i in range(6)]
        self.listing = [rule("d-7", "Provide these records:"),
                        rule("d-7-i", "A dated notice; and"), rule("d-7-ii", "A copy of the form.")]

    def test_explicit_nested_paragraph_protects_the_whole_small_list(self):
        for ref in ("section 2222.71(d)(7)", "§ 2222.71 (d) (7)"):
            hits = shortlist("What records are needed under " + ref + "?", self.noise + self.listing)
            self.assertEqual(len(hits), 5)
            self.assertTrue({"d-7", "d-7-i", "d-7-ii"} <= {h["citation"]["anchor"] for h in hits})

    def test_number_alone_wrong_source_or_ambiguous_edition_cannot_override_ranking(self):
        for query, extra in [("2222.71", []), ("2222.70(d)(7)", []), ("2222.71(d)(70)", []),
                             ("2222.71(d)(7)", [rule("d-7", "Other:", edition="2017")])]:
            hits = shortlist(query, self.noise + self.listing + extra)
            self.assertEqual([h["dense_rank"] for h in hits], list(range(1, 6)))

    def test_unrelated_definition_does_not_replace_a_requested_reference(self):
        hits = [rule("e", "Requirements do not apply to:"),
                rule("e-1", "A credit union as that term is defined in 8 CFR 123.45."),
                rule("a", "Deposit means any amount paid.", source="CFPB-2222.73")]
        question = "What is the credit union exemption in § 2222.71(e) and where is that category defined?"
        self.assertEqual(guard(question, hits, [0, 2]), ("abstain", []))
        self.assertEqual(guard(question, hits, [0, 1, 2]), ("supported", [0, 1]))
        self.assertEqual(guard("What does deposit mean?", hits, [2]), ("supported", [2]))
        self.assertEqual(guard(question + " What does deposit mean?", hits, [0, 1, 2]),
                         ("supported", [0, 1, 2]))

    def test_sibling_references_are_distinguished_by_the_term_asked_for(self):
        hits = [rule("c", "The following institutions are exempt:"),
                rule("c-1", "A savings association as that term is defined in § 201.3; or"),
                rule("c-2", "A credit union as that term is defined in 8 CFR 102.4.")]
        question = "What is the credit union exemption, and where is that institution defined?"
        self.assertEqual(guard(question, hits, [0, 1, 2]), ("supported", [0, 2]))
        self.assertEqual(guard(question, hits, [0, 1]), ("abstain", []))
        both = "Where are a credit union and a savings association defined?"
        self.assertEqual(guard(both, hits, [0, 1, 2]), ("supported", [0, 1, 2]))
        self.assertEqual(guard(both, hits, [0, 2]), ("abstain", []))
        self.assertEqual(guard("List the exemptions.", hits, [0, 1, 2]), ("supported", [0, 1, 2]))


class ProcedureTests(unittest.TestCase):
    question = "How is the relief team assigned and what happens if the relief team is unavailable?"
    first = "4. A relief team is assigned in alphabetical order.\n"
    second = "5. If the relief team is unable to assist, select the next team."

    def test_restore_full_adjacent_steps_from_overlapping_windows(self):
        noise = [item("Other instructions.", i * 25, page=6) for i in range(6)]
        a = item(self.first + self.second[:38], 0)
        b = item(self.second, len(self.first))
        hits = shortlist(self.question, noise + [item(self.first[:15], 0), b, a])
        self.assertIn(a["text"], [h["text"] for h in hits])
        self.assertIn(b["text"], [h["text"] for h in hits])
        self.assertEqual(len(hits), 5)

    def test_reject_partial_procedure_or_unrelated_fallback(self):
        a = item(self.first, 0)
        b = item(self.second, len(self.first))
        self.assertEqual(guard(self.question, [a, b], [0, 1]), ("supported", [0, 1]))
        self.assertEqual(guard(self.question, [a, b], [0]), ("abstain", []))
        self.assertEqual(guard(self.question, [a, b], [1]), ("abstain", []))
        for different in ({"page": 8}, {"source": "Other"}, {"edition": "2018"}, {"anchor": "5.2"}):
            other = item(self.second, len(self.first), **different)
            self.assertEqual(guard(self.question, [a, other], [0, 1]), ("abstain", []))
        partial = item(self.first + self.second[:38], 0)
        self.assertEqual(guard(self.question, [partial], [0]), ("abstain", []))
        self.assertEqual(guard("How is the relief team assigned?", [a], [0]), ("supported", [0]))

    def test_combined_window_can_cover_both_steps(self):
        both = item(self.first + self.second, 0)
        self.assertEqual(guard(self.question, [both], [0]), ("supported", [0]))

    def test_heading_cannot_complete_a_truncated_primary_instruction(self):
        incomplete = item("4. Selection. The relief team is assigned in", 0)
        fallback = item(self.second, len(self.first))
        self.assertEqual(guard(self.question, [incomplete, fallback], [0, 1]), ("abstain", []))

    @patch.dict(os.environ, {"MISTRAL_API_KEY": "offline", "OPENAI_API_KEY": "offline"})
    def test_model_sees_source_order_but_still_has_to_verify_both_steps(self):
        hits = [item(self.second, len(self.first)), item(self.first, 0)]
        model = Mock()
        model.invoke.return_value = AIMessage(content='{"parts":[["E2"],[]]}')
        self.assertEqual(classify(self.question, hits, model, Mock()), ("abstain", []))
        evidence = json.loads(model.invoke.call_args.args[0][1].content)["passages"]
        self.assertEqual(evidence["E1"]["previous_step"], "E2")
        self.assertEqual(evidence["E2"]["next_step"], "E1")
        self.assertIn("previous_step", model.invoke.call_args.args[0][0].content)
        model.invoke.return_value = AIMessage(content='{"parts":[["E2"],["E1"]]}')
        self.assertEqual(classify(self.question, hits, model, Mock()), ("supported", [0, 1]))
        hits[1]["citation"]["edition"] = "2021"
        self.assertEqual(classify(self.question, hits, model, Mock()), ("abstain", []))
        evidence = json.loads(model.invoke.call_args.args[0][1].content)["passages"]
        self.assertNotIn("previous_step", evidence["E1"])
        self.assertNotIn("previous_step", model.invoke.call_args.args[0][0].content)
