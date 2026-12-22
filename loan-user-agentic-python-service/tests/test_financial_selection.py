"""Independent verification of the selection contract and citation relevance."""
import json
import os
import unittest
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage

from src.rag.financial_evidence import classify
from src.rag.financial_guards import guard


def hit(text, anchor, *, page=None, edition="2015", source="Test"):
    ref = dict(source_id=source, edition=edition, historical=page is not None,
               authority="historical_manual" if page else "regulation", anchor=anchor,
               parent_anchors=["a"] if "-" in anchor else [])
    if page:
        ref.update(page=page, start=0)
    return dict(citation=ref, text=text)


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"MISTRAL_API_KEY": "offline", "OPENAI_API_KEY": "offline"}))
        self.model = Mock()
        self.rules = [hit("An eligible applicant means a member who:", "a"),
                      hit("applies for a renewal following retirement;", "a-1"),
                      hit("applies for leave;", "a-2"),
                      hit("applies for medical leave after surgery.", "a-3")]
        self.question = "Which applicants qualify for renewal following retirement or medical leave after surgery?"

    def invoke(self, body):
        self.model.invoke.return_value = AIMessage(content=json.dumps(body))
        return classify(self.question, self.rules, self.model, Mock())

    def test_schema_limits_choices_and_requires_explicit_missing_group(self):
        self.assertEqual(self.invoke({"parts": [[]]}), ("abstain", []))
        fmt = self.model.invoke.call_args.kwargs["response_format"]
        self.assertEqual(fmt["type"], "json_schema")
        self.assertTrue(fmt["json_schema"]["strict"])
        schema = fmt["json_schema"]["schema"]
        self.assertEqual(schema["required"], ["parts"])
        self.assertFalse(schema["additionalProperties"])
        groups = schema["properties"]["parts"]
        self.assertEqual(groups["minItems"], 1)
        self.assertEqual(groups["items"]["items"]["enum"], ["E1", "E2", "E3", "E4"])
        self.assertEqual(self.model.invoke.call_count, 1)

    def test_invalid_output_never_counts_as_abstention(self):
        for bad in ([], [["E1", "E1"]], [["E5"]], [["E1"], ["bad"]], [False]):
            result, selected = self.invoke({"parts": bad})
            self.assertTrue(result.startswith("invalid_"))
            self.assertEqual(selected, [])

    def test_alternatives_use_the_specific_items_without_generic_sibling(self):
        self.assertEqual(self.invoke({"parts": [["E1", "E2"], ["E1", "E3", "E4"]]}),
                         ("supported", [0, 1, 3]))
        passages = json.loads(self.model.invoke.call_args.args[0][1].content)["passages"]
        self.assertEqual(passages["E2"]["alternative"], 1)
        self.assertEqual(passages["E4"]["alternative"], 2)
        self.assertNotIn("alternative", passages["E3"])
        self.assertEqual(self.invoke({"parts": [["E1", "E2"], []]}), ("abstain", []))
        self.assertEqual(self.invoke({"parts": [["E1", "E2"], ["E1", "E3"]]}), ("abstain", []))

    def test_tied_or_unrelated_list_never_implies_a_specific_choice(self):
        self.rules.append(hit("Medical leave after surgery for residents.", "a-4"))
        self.invoke({"parts": [[]]})
        passages = json.loads(self.model.invoke.call_args.args[0][1].content)["passages"]
        self.assertFalse(any("alternative" in p for p in passages.values()))

    def test_filter_cannot_remove_the_only_evidence_for_a_separate_fact(self):
        # The generic sibling can be trimmed from a group with stronger
        # evidence, but a heading alone cannot stand in for a removed item.
        for third in (["E3"], ["E1", "E3"]):
            with self.subTest(third=third):
                self.assertEqual(self.invoke({"parts": [["E1", "E2"], ["E4"], third]}),
                                 ("abstain", []))

    def test_follow_up_request_does_not_prune_a_third_item(self):
        self.question += " Also include the separate ordinary leave rule."
        self.assertEqual(self.invoke({"parts": [["E1", "E2"], ["E4"], ["E3"]]}),
                         ("supported", [0, 1, 2, 3]))

    def test_single_recipient_excludes_background_from_another_page(self):
        question = "Who gets a previously closed file when it reopens again?"
        direct = hit("If a file reopens after it closed, it is assigned to the next inspector.", "2.04", page=6)
        earlier = hit("The inspector keeps all files until the file is closed.", "2.04", page=5)
        self.assertEqual(guard(question, [earlier, direct], [0, 1]), ("supported", [1]))
        self.assertEqual(guard(question, [direct, earlier], [0, 1]), ("supported", [0]))
        self.assertEqual(guard(question, [direct, earlier], [1]), ("abstain", []))
        self.assertEqual(guard("Under archived procedures, " + question, [direct, earlier], [0, 1]),
                         ("supported", [0]))

    def test_repeated_default_after_reinstatement_needs_the_specific_event(self):
        self.question = ("In the archived VA manual, who is assigned the case if the loan "
                         "defaults again after reinstatement?")
        earlier = hit("A loan in default is assigned to a technician until reinstated.", "3", page=5)
        event = hit("If a loan goes into default after it has reinstated, it is assigned to a new technician.",
                    "3", page=6)
        self.rules = [event, earlier]
        self.assertEqual(self.invoke({"parts": [["E2"]]}), ("invalid_citation", []))
        self.assertEqual(self.invoke({"parts": [["E1"]]}), ("supported", [0]))
        self.assertEqual(guard(self.question, [earlier, event], [0, 1]), ("supported", [1]))
        self.assertEqual(guard(self.question, [earlier], [0]), ("abstain", []))
        reversed_event = hit("After a loan is in default, its reinstatement is assigned to a clerk.", "3", page=7)
        self.assertEqual(guard(self.question, [reversed_event], [0]), ("abstain", []))

    def test_reinstatement_after_default_cannot_cite_a_subsequent_default(self):
        self.question = "Who gets the loan if it is reinstated after default?"
        wrong = hit("If a loan goes into default after it has reinstated, it is assigned to a technician.",
                    "3", page=7)
        right = hit("If a loan is reinstated after default, it is assigned to a clerk.", "3", page=8)
        self.assertEqual(guard(self.question, [wrong], [0]), ("abstain", []))
        self.assertEqual(guard(self.question, [wrong, right], [0, 1]), ("supported", [1]))
        self.rules = [wrong, right]
        self.assertEqual(self.invoke({"parts": [["E1"]]}), ("invalid_citation", []))
        self.assertEqual(self.invoke({"parts": [["E2"]]}), ("supported", [1]))

    def test_multi_part_or_ambiguous_event_keeps_complementary_pages(self):
        direct = hit("If a file reopens after it closed, it is assigned to the next inspector.", "2.04", page=6)
        earlier = hit("A file is assigned to the original inspector until closed.", "2.04", page=5)
        question = "Who gets a previously closed file when it reopens again?"
        mixed = question + " And who keeps it before closure?"
        self.assertEqual(guard(mixed, [direct, earlier], [0, 1]), ("supported", [0, 1]))
        other = hit(direct["text"], "2.04", page=7)
        self.assertEqual(guard(question, [direct, other], [0, 1]), ("supported", [0, 1]))
        self.assertEqual(guard("Who gets a file?", [direct, earlier], [0, 1]), ("supported", [0, 1]))

    def test_separate_scope_reference_does_not_answer_specific_definition_lookup(self):
        hits = [hit("The following are exempt:", "a"),
                hit("A qualified club as that term is defined in 12 CFR 5.1.", "a-1"),
                hit("This applies to any savings fund, as that term is defined in § 42.1.", "b")]
        lookup = "Which provisions exempt a qualified club and where is it defined?"
        self.assertEqual(guard(lookup, hits, [0, 1, 2]), ("supported", [0, 1]))
        self.assertEqual(guard(lookup + " Also explain the general rule.", hits, [0, 1, 2]),
                         ("supported", [0, 1, 2]))
        self.assertEqual(guard("Where are a qualified club and a savings fund defined?", hits, [0, 1, 2]),
                         ("supported", [0, 1, 2]))

    def test_manual_cannot_identify_present_staff(self):
        hits = [hit("The designated relief officer will cover the desk.", "1.4", page=4)]
        for question in ("Who is covering our office right now?", "Which officer is on shift today?",
                         "Who is currently on duty?", "What is the rule and who is on call tonight?"):
            with self.subTest(question=question):
                self.assertEqual(guard(question, hits, [0]), ("abstain", []))
        for question in ("Who normally covers the desk?", "What does the manual say about on-call duties?",
                         "Who is assigned if the current owner retires?"):
            self.assertEqual(guard(question, hits, [0]), ("supported", [0]))

    def test_present_shift_does_not_need_a_time_adverb(self):
        hits = [hit("The designated officer covers the desk.", "1.4", page=4)]
        for question in ("Who is on duty at the regional office?", "Who's on call?",
                         "Which employee is on shift?", "Which staff members are on duty now?"):
            with self.subTest(question=question):
                self.assertEqual(guard(question, hits, [0]), ("abstain", []))
        for question in ("Who is normally on duty?", "Who was on duty?",
                         "Who is on call when the office closes?", "Who is working under the policy if it floods?"):
            with self.subTest(question=question):
                self.assertEqual(guard(question, hits, [0]), ("supported", [0]))

    def test_manual_event_preserves_indices_and_refusal_path(self):
        self.rules = [hit("A file is assigned to a trainee at intake.", "3", page=1),
                      hit("If a closed file reopens, it is subsequently assigned to a reviewer.", "3", page=2)]
        self.question = "Who gets a closed file when it reopens?"
        self.assertEqual(self.invoke({"parts": [["E2"]]}), ("supported", [1]))
        payload = json.loads(self.model.invoke.call_args.args[0][1].content)
        self.assertEqual(set(payload["passages"]), {"E1", "E2"})
        fmt = self.model.invoke.call_args.kwargs["response_format"]
        self.assertEqual(fmt["json_schema"]["schema"]["properties"]["parts"]["items"]["items"]["enum"],
                         ["E2"])
        self.assertEqual(self.invoke({"parts": [["E1"]]}), ("invalid_citation", []))
        self.assertEqual(self.invoke({"parts": [[]]}), ("abstain", []))
        self.question += " And who handles intake?"
        self.assertEqual(self.invoke({"parts": [["E1"], ["E2"]]}), ("supported", [0, 1]))

    def test_two_consecutive_steps_do_not_admit_background(self):
        self.rules = [hit("Old instructions.", "5", page=1),
                      hit("1. The relief team is picked in order.", "5", page=2),
                      hit("2. If the relief team is unable to work, call the next team.", "5", page=2)]
        self.rules[-1]["citation"]["start"] = len(self.rules[1]["text"]) + 1
        self.question = "How is a relief team chosen and what happens if the relief team is unavailable?"
        self.assertEqual(self.invoke({"parts": [["E2"], ["E3"]]}), ("supported", [1, 2]))
        self.assertEqual(self.invoke({"parts": [["E1", "E2"], ["E3"]]}), ("invalid_citation", []))
        self.assertEqual(self.invoke({"parts": [["E2"], []]}), ("abstain", []))
