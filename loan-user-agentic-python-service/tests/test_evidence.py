"""Offline checks of source structure, budget exclusions and exact local quotations."""

import json
import unittest
from unittest.mock import Mock, patch

from src.rag import citations, evidence
from src.rag.ingestion import IngestionError, ingest


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = ingest()

    def pdf(self, key="LOAD-010@1.0", group="active"):
        doc = self.snapshot[group][key]
        return {**doc, **doc["sections"][0], "chunk_id": "a" * 64}

    def markdown(self, text):
        return dict(self.pdf(), page=None, path="example.md", text=text)

    def answer(self, hit, first, last, statement):
        _, spans = evidence.prepare(hit)
        draft = {"outcome": "answer", "claims": [{
            "source": "E1", "first_line": first, "last_line": last, "statement": statement,
        }]}
        return citations.resolve(json.dumps(draft), {"E1": hit}, use_lines=True, contexts={"E1": spans})

    def test_pdf_cells_are_recovered_from_layout_and_cited_with_the_heading(self):
        hit = self.pdf()
        blocks, _ = evidence.prepare(hit)
        table = next(block for block in blocks if "rows" in block)
        self.assertEqual(table["header_line"], 3)
        self.assertEqual(table["rows"][1], {"first_line": 5, "last_line": 5, "cells": {
            "Coverage role": "Senior loan officer", "Maximum active": "30 loans",
            "Example free capacity": "24 active leaves 6 slots",
        }})
        result = self.answer(hit, 5, 5, "The senior limit is 30 loans.")
        citation, = result["citations"]
        self.assertEqual(citation["quote"], "\n".join(hit["text"].splitlines()[2:5]))
        self.assertEqual(citation["page"], 2)
        self.assertNotIn("Operations lead", citation["quote"])

    def test_role_spacing_cannot_select_a_neighboring_pdf_limit(self):
        hit = self.pdf()
        for role, value in (("senior  loan officer", "30"), ("senior\nloan officer", "30"),
                            ("loan officer", "20"), ("operations lead", "12")):
            with self.subTest(role=role):
                rules = evidence.workload_rules(f"What is the workload limit for a {role}?", {"E1": hit})
                self.assertEqual([r.value for r in rules], [value])
        self.assertEqual(evidence.workload_rules("How many loans does a loan officer have?", {"E1": hit}), [])

    def test_pdf_selection_checks_the_requested_field_even_when_the_example_is_in_the_quote(self):
        hit = self.pdf()
        items, selections = evidence.choices("E3", hit)
        row = next(item for item in items if item.get("key") == {"Coverage role": "Senior loan officer"})
        field = next(f for f in row["fields"] if f["column"] == "Maximum active")
        self.assertEqual(field["value"], "30 loans")
        for value in (30, 24, 20):
            with self.subTest(value=value):
                content = json.dumps({"outcome": "answer", "claims": [
                    {"id": field["id"], "statement": f"The maximum is {value} loans."},
                ]})
                result = citations.resolve(content, {"E3": hit}, selections=selections)
                if value == 30:
                    self.assertEqual(result["citations"][0]["quote"], "\n".join(hit["text"].splitlines()[2:5]))
                else:
                    self.assertEqual(result["failure_detail"], "unsupported_number")
                    self.assertFalse(result["citations"])

    def test_wrapped_cell_requires_the_continuation_in_the_retrieved_text(self):
        doc = self.snapshot["active"]["LOAD-010@1.0"]
        section = next(s for s in doc["sections"] if s["section"] == "9")
        hit = {**doc, **section, "chunk_id": "b" * 64}
        blocks, _ = evidence.prepare(hit)
        row = blocks[0]["rows"][0]
        self.assertEqual((row["first_line"], row["last_line"]), (2, 3))
        self.assertTrue(row["cells"]["When to consult it"].endswith("chat transfer."))
        partial = dict(hit, text="\n".join(hit["text"].splitlines()[:2]))
        blocks, _ = evidence.prepare(partial)
        self.assertNotIn("rows", blocks[0])
        self.assertNotIn("transfer.", blocks[0]["text"])

    def test_pdf_context_must_match_the_passage_and_edition(self):
        old = self.pdf("SLA-009@1.0", "archived")
        blocks, _ = evidence.prepare(old)
        self.assertTrue(any("rows" in block for block in blocks))
        for change in ({"path": "../fake.pdf"}, {"page": 2}, {"version": "8.1"},
                       {"text": "\n".join(old["text"].splitlines()[3:])}):
            with self.subTest(change=change):
                blocks, _ = evidence.prepare(dict(old, **change))
                self.assertFalse(any("rows" in block for block in blocks))

    def test_unverified_pdf_cannot_provide_layout(self):
        with patch.object(evidence, "verified_bytes", side_effect=IngestionError("checksum mismatch")):
            with self.assertRaises(IngestionError):
                evidence.prepare(self.pdf())

    def test_pdf_columns_must_align_and_share_a_border(self):
        def layout(offset, gap):
            def draw(visitor_operand_before, visitor_text):
                identity = [1, 0, 0, 1, 0, 0]
                for y, font, labels, shift in (
                    (90, "Bold", ("Time allowed", "Desk"), 0),
                    (70 - gap, "Regular", ("48 hours", "Blue team"), offset),
                ):
                    visitor_operand_before(b"re", [10, y, 200, 20], identity, identity)
                    for x, text in zip((15, 120 + shift), labels):
                        visitor_text(text, identity, [1, 0, 0, 1, x, y + 5], {"/BaseFont": font}, 10)
            page = Mock()
            page.extract_text.side_effect = draw
            return evidence._page_rows(page)

        hit = {"page": 1, "text": "Time allowed Desk\n48 hours Blue team"}
        for offset, gap in ((0, 0), (10, 0), (0, 20)):
            with patch.object(evidence, "_pdf_rows", return_value=layout(offset, gap)):
                blocks, _ = evidence.prepare(hit)
            if offset or gap:
                self.assertNotIn("rows", blocks[0])
            else:
                self.assertEqual(blocks[0]["rows"][0]["cells"], {"Time allowed": "48 hours", "Desk": "Blue team"})

    def test_markdown_column_order_values_and_multiple_tables(self):
        hit = self.markdown(
            "Summary\n\n| Hours | Unit name |\n| ---: | :--- |\n| 7 | First \\| shift |\n\n"
            "Unit name | Days\n--- | ---\nSecond shift | 8"
        )
        blocks, spans = evidence.prepare(hit)
        self.assertEqual(blocks[1]["rows"][0]["cells"], {"Hours": "7", "Unit name": "First \\| shift"})
        self.assertEqual(blocks[2]["rows"][0]["cells"], {"Unit name": "Second shift", "Days": "8"})
        self.assertEqual(spans[5], (3, 5))
        self.assertEqual(spans[9], (7, 9))
        self.assertNotIn(4, spans)

    def test_repeated_headers_never_become_data_or_join_separate_rows(self):
        header = "Role | Maximum active\n---|---\n"
        hit = self.markdown(header + "Loan officer | 14 loans\n" + header + "Senior loan officer | 32 loans")
        blocks, spans = evidence.prepare(hit)
        self.assertEqual([b["header_line"] for b in blocks], [1, 4])
        self.assertEqual([len(b["rows"]) for b in blocks], [1, 1])
        self.assertEqual(spans, {3: (1, 3), 6: (4, 6)})

    def test_identical_pdf_headers_use_their_own_adjacent_rectangles(self):
        def draw(visitor_operand_before, visitor_text):
            matrix = [1, 0, 0, 1, 0, 0]
            for y, bold, cells in ((100, True, ("Role", "Maximum active")),
                                   (80, False, ("Loan officer", "14 loans")),
                                   (50, True, ("Role", "Maximum active")),
                                   (30, False, ("Senior loan officer", "32 loans"))):
                visitor_operand_before(b"re", [0, y, 200, 20], matrix, matrix)
                for x, value in zip((10, 110), cells):
                    visitor_text(value, matrix, [1, 0, 0, 1, x, y + 5],
                                 {"/BaseFont": "Bold" if bold else "Regular"}, 10)
        page = Mock()
        page.extract_text.side_effect = draw
        hit = dict(self.pdf(), text="Role Maximum active\nLoan officer 14 loans\n"
                   "Role Maximum active\nSenior loan officer 32 loans")
        with patch.object(evidence, "_pdf_rows", return_value=evidence._page_rows(page)):
            blocks, spans = evidence.prepare(hit)
            self.assertEqual(spans, {2: (1, 2), 4: (3, 4)})
            self.assertEqual(blocks[1]["rows"][0]["cells"]["Maximum active"], "32 loans")

    def test_split_or_ambiguous_row_cannot_donate_a_value(self):
        for text in ("Role | Maximum active\n---|---\nSenior loan officer | 32",
                     "Role | Maximum active | Unit\n---|---|---\nSenior loan officer | 32 |",
                     "Senior loan officer | 32 loans",
                     "Role | Maximum active\n---|---\nSenior loan officer | 32 loans*",
                     "Role | Maximum active\n---|---\nSenior loan officer | 32 loans*\n* Missing rest",
                     "Role | Maximum active\n---|---\nSenior loan officer | 32 loans*\n\n"
                     "Role | Maximum active\n---|---\nLoan officer | 14 loans*\n* A different table's exception.",
                     "Role | Maximum active loans\n---|---\nSenior loan officer | 3*2\n* Only during coverage.",
                     "Role | Maximum active loans\n---|---\nSenior loan officer | 32 files"):
            with self.subTest(text=text):
                self.assertFalse(evidence.workload_rules("Senior loan officer workload limit?", {"E1": self.markdown(text)}))

    def test_marked_unit_and_reordered_cells_use_the_applicable_note(self):
        hit = self.markdown("Maximum active | Unit | Role\n---|---|---\n"
                            "32[^2] | loans | Senior loan officer\n\n[^2]: Only during coverage.")
        rule, = evidence.workload_rules("Senior loan officer workload limit?", {"E1": hit})
        self.assertEqual((rule.value, rule.unit, rule.notes), ("32", "loans", ("Only during coverage.",)))
        self.assertEqual(rule.table["value_column"], 0)

    def test_role_column_remains_the_selection_key_when_columns_move(self):
        hit = self.markdown("Maximum active | Unit | Role\n---|---|---\n32 | loans | Senior loan officer")
        items, selections = evidence.choices("E1", hit)
        self.assertEqual(items[0]["key"], {"Role": "Senior loan officer"})
        field, unit = items[0]["fields"]
        self.assertEqual(field["column"], "Maximum active")
        self.assertNotIn("32", selections[unit["id"]].support)

    def test_example_with_matching_number_is_not_a_citation_for_the_maximum(self):
        hit = self.markdown("Role | Maximum active | Example\n---|---|---\n"
                            "Senior loan officer | 32 loans | 32 loans")
        sources = {"E1": hit}
        rule, = evidence.workload_rules("Senior loan officer workload limit?", sources)
        items, selections = evidence.choices("E1", hit)
        for field in items[0]["fields"]:
            content = json.dumps({"outcome": "answer", "claims": [
                {"id": field["id"], "statement": "The maximum is 32 loans."},
            ]})
            result = citations.resolve(content, sources, selections=selections, rule=rule)
            self.assertEqual(bool(result["citations"]), field["column"] == "Maximum active")

    def test_qualified_roles_and_another_rows_note_cannot_define_a_maximum(self):
        for row in ("Former senior loan officer | 32 loans",
                    "Senior loan officer during emergencies | 32 loans",
                    "Loan officer | 14 loans*\n* A senior loan officer has a limit of 22 loans."):
            with self.subTest(row=row):
                hit = self.markdown("Role | Maximum active\n---|---\n" + row)
                self.assertFalse(evidence.workload_rules("Senior loan officer workload limit?", {"E1": hit}))

    def test_sentences_in_other_table_cells_do_not_become_conditions(self):
        hit = self.markdown("Role | Maximum active | Example\n---|---|---\n"
                            "Senior loan officer | 32 loans | 10 active\n"
                            "Loan officer | 14 loans | 12 active. During an outage, the limit is 7 loans.")
        q = "Senior loan officer workload limit?"
        rule, = evidence.workload_rules(q, {"E1": hit})
        self.assertEqual(evidence.workload_conditions(q, {"E1": hit}, rule), [])

    def test_indented_note_continuation_stays_with_its_row(self):
        note = "During an outage, the limit is 15 loans.\n   Unless a supervisor waives this condition."
        hit = self.markdown("Role | Maximum active\n---|---\nSenior loan officer | 32 loans*\n* " + note)
        rule, = evidence.workload_rules("Senior loan officer workload limit?", {"E1": hit})
        self.assertEqual(rule.notes, (note,))
        self.assertEqual(list(evidence.table_ranges(hit["text"])), [(0, hit["text"].index("* During"), len(hit["text"]))])

    def test_qualifiers_are_specific_to_the_row_and_role(self):
        q = "Senior loan officer workload limit?"
        header = "Role | Maximum active\n---|---\nSenior loan officer | 32 loans"
        wrong = self.markdown(header + "*\n* During an outage, a loan officer can hold only 12 loans.")
        self.assertFalse(evidence.workload_rules(q, {"E1": wrong}))
        note = "During an outage, pause coverage and ask the operations lead."
        row = self.markdown("Role | Maximum active | Exception\n---|---|---\n"
                            "Loan officer | 14 loans | During an outage, pause all handoffs.\n"
                            "Senior loan officer | 32 loans | " + note)
        rule, = evidence.workload_rules(q, {"E1": row})
        self.assertEqual(evidence.workload_conditions(q, {"E1": row}, rule), [("E1", note)])

    def test_unmarked_table_keeps_a_following_markdown_list_condition(self):
        q = "Senior loan officer workload limit?"
        note = "If the projected count exceeds the limit, pause coverage."
        hit = self.markdown("Role | Maximum active\n---|---\nSenior loan officer | 32 loans\n\n* " + note)
        rule, = evidence.workload_rules(q, {"E1": hit})
        hits = {"E1": hit, "E2": self.markdown("* During an outage, the limit falls to 12 loans.")}
        self.assertEqual(evidence.workload_conditions(q, hits, rule), [("E1", note)])

    def test_ambiguous_or_incomplete_markdown_is_preserved_without_guessing(self):
        for text in ("| Unit | unit |\n| --- | --- |\n| First | 8 |",
                     "A | B\n--- | ---\nA | B | C", "Role | Value\nFirst | 9",
                     "```text\nA | B\n--- | ---\nA | B\n```",
                     "| First | 11 |\n| Second | 42 |"):
            with self.subTest(text=text):
                blocks, _ = evidence.prepare(self.markdown(text))
                self.assertEqual([b["text"] for b in blocks], [text])

    def test_neighbors_and_headings_are_display_context_only(self):
        hit = self.markdown("| Unit | 2026 ceiling |\n| --- | --- |\n| First | 11 |\n| Second | 42 |")
        for number in (11, 2026):
            result = self.answer(hit, 4, 4, f"The second ceiling is {number}.")
            self.assertEqual(result["failure_detail"], "unsupported_number")
            self.assertEqual(result["citations"], [])
        for first, last in ((1, 1), (2, 2), (1, 4), (3, 4)):
            self.assertEqual(self.answer(hit, first, last, "Check the unit.")["reason"], "invalid_citation")
        quote = self.answer(hit, 4, 4, "The second ceiling is 42.")["citations"][0]["quote"]
        self.assertEqual(quote, hit["text"])

    def test_wrapped_conditions_stay_with_their_list_item(self):
        item = "1. Accept the request only if the file is ready.\r\nExcept on a documented hold."
        hit = self.markdown(item + "\r\n2. Perform the separate review.")
        blocks, _ = evidence.prepare(hit)
        self.assertEqual(len(blocks), 2)
        self.assertIn("Except", blocks[0]["text"])
        self.assertEqual(self.answer(hit, 1, 1, "Check the file.")["citations"][0]["quote"], item)
        self.assertEqual(self.answer(hit, 1, 3, "Check the file.")["reason"], "invalid_citation")

    def test_oversized_context_rejects_the_answer_instead_of_truncating(self):
        hit = self.markdown("Department | Limit\n--- | ---\n" + "x" * 900 + " | 40\nSecond unit | 42")
        result = self.answer(hit, 4, 4, "The limit is 42.")
        self.assertEqual(result["failure_detail"], "invalid_line_range")
        self.assertEqual(result["citations"], [])
