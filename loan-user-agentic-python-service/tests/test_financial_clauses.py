"""Synthetic hierarchy tests, independent of the benchmark questions."""

import unittest

from src.rag.financial_clauses import parent_links, select


def row(anchor, text, rank, *, source="S", edition="1", authority="regulation"):
    parts = anchor.split("-")
    citation = dict(source_id=source, edition=edition, authority=authority, anchor=anchor,
                    parent_anchors=["-".join(parts[:i]) for i in range(1, len(parts))])
    return dict(rank=rank, text=text, citation=citation, score=1 / rank)


class ClauseTests(unittest.TestCase):
    def test_deep_parent_and_companion_keep_top_three(self):
        hits = [row("a", "Activities:", 1), row("b", "Note.", 2), row("a-2-i", "Forms", 3),
                row("c", "Other", 4), row("d", "Extra", 5), row("a-2-ii", "Letters", 6),
                row("a-2", "Collect these:", 7)]
        result = select("Which documents?", hits)
        self.assertEqual([h["dense_rank"] for h in result], [1, 2, 3, 7, 6])
        self.assertEqual([h["rank"] for h in result], [1, 2, 3, 4, 5])
        self.assertEqual(parent_links(result), {2: 3, 4: 3, 3: 0})
        self.assertEqual(hits[-1]["rank"], 7)

    def test_lexical_match_promotes_relevant_sibling(self):
        hits = [row("b", "Required:", 1), row("x", "Note.", 2), row("b-1", "Invoices", 3),
                row("y", "More", 4), row("b-2", "Emails", 5), row("b-3", "Receipts", 6)]
        self.assertEqual(select("Invoices and receipts", hits)[3]["dense_rank"], 6)

    def test_scope_boundaries_and_split_lead_ins(self):
        child = row("a-1", "Item", 1)
        for parent in [row("a", "List:", 2, source="other"), row("a", "List:", 2, edition="0"),
                       row("a", "List:", 2, authority="official_interpretation"), row("a", "Title.", 2)]:
            self.assertFalse(parent_links([child, parent]))
        self.assertFalse(parent_links([child, row("a", "First:", 2), row("a", "Second:", 3)]))
        self.assertEqual(select("No results", []), [])
