"""Isolated fixtures. No external files, downloads, credentials or model calls."""

import json
import unittest
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from src.rag import financial
from src.rag.ingestion import IngestionError, LIBRARY, SNAPSHOT
from src.rag.manifest import read_manifest

HTML = """
<h1>§ 1024.40   Continuity of contact.</h1>
<nav>Unrelated navigation</nav>
<p class="regdown-block level-0" data-label="a" id="a"><strong>(a) Contact.</strong> Sample rule.</p>
<p class="regdown-block" data-label="" id="wrapper"><div>
<button data-section="Example subject.">Expand</button>
<p class="regdown-block" data-label="40-a-Interp-1" id="40-a-Interp-1">Example &amp; interpretation.</p>
</div></p>
<p class="regdown-block" data-label="a-1-i" id="a-1-i">(i) See <a href="../30/#b">scope</a>.</p>
<script>Never include this</script>
"""


def manual_pdf(edit=None):
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    content = {
        16: ["Outside selection", "2.05 CASE ASSIGNMENT AND REASSIGNMENT", "First rule"],
        17: ["Continuation", "2.06 CASELOAD REDISTRIBUTION", "Second rule"],
        18: ["20 days: review required", "21 days: redistribution optional"],
        19: ["Another condition"],
        20: ["Last condition", "2.07 ACCESSING VALERI", "Outside selection"],
    }
    if edit:
        edit(content)
    for number in range(1, 21):
        page = writer.add_blank_page(width=400, height=500)
        if number not in content:
            continue
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        lines = ["VA Manual 26-3, Revised", "June 9, 2017", f"2-{number - 7}", *content[number]]
        stream = DecodedStreamObject()
        stream.set_data(("BT /F1 10 Tf 14 TL 20 470 Td " +
                         " ".join(f"({line}) Tj T*" for line in lines) + " ET").encode())
        page[NameObject("/Contents")] = stream
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


class FinancialTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.home / "sources"
        self.root.mkdir()
        self.cfpb, self.va = financial.CATALOG[-2:]
        self.path = self.root / self.cfpb.filename
        self.path.write_bytes(HTML.encode())
        checksum = financial.extract(self.cfpb, self.root)["content_sha256"]
        self.sample = replace(self.cfpb, reviewed_sha256=checksum)

    def test_anchors_comments_links_and_no_navigation(self):
        rows = financial.regulation(self.cfpb, HTML.encode())
        self.assertEqual([r["anchor"] for r in rows], ["a", "40-a-Interp-1", "a-1-i"])
        self.assertEqual(rows[1]["heading"], "Example subject.")
        self.assertEqual(rows[1]["authority"], "official_interpretation")
        self.assertEqual(rows[1]["text"], "Example & interpretation.")
        self.assertEqual(rows[2]["url"], self.cfpb.url + "#a-1-i")
        self.assertEqual(rows[2]["references"], [financial.CFPB + "30/#b"])
        self.assertNotIn("navigation", str(rows))
        self.assertNotIn("Never include", str(rows))

    def test_wrong_section_duplicate_anchor_truncation_and_unexpected_table(self):
        for html in (HTML.replace("1024.40", "1024.31"), HTML.replace("a-1-i", "a"),
                     HTML.split("scope")[0], HTML.replace("Sample", "<table>Change</table>")):
            with self.subTest(html=html), self.assertRaises(IngestionError):
                financial.regulation(self.cfpb, html.encode())

    def test_real_pdf_reader_preserves_page_and_section_boundaries(self):
        rows = financial.manual(self.va, manual_pdf())
        self.assertEqual([r["page"] for r in rows], [16, 17, 17, 18, 19, 20])
        self.assertEqual(rows[1]["anchor"], "2.05")
        self.assertEqual(rows[2]["anchor"], "2.06")
        self.assertIn("review required", rows[3]["text"])
        self.assertIn("redistribution optional", rows[3]["text"])
        self.assertTrue(rows[3]["url"].endswith("#page=18"))
        self.assertTrue(all(r["authority"] == "historical_manual" for r in rows))
        self.assertNotIn("Outside selection", str(rows))

    def test_reject_missing_page_boundary_or_unreviewed_pdf(self):
        for edit in (lambda c: c.pop(19), lambda c: c[20].pop(1), lambda c: c[17].pop(1)):
            with self.assertRaises(IngestionError):
                financial.manual(self.va, manual_pdf(edit))
        (self.root / self.va.filename).write_bytes(manual_pdf())
        with self.assertRaisesRegex(IngestionError, "checksum"):
            financial.extract(self.va, self.root)

    def test_preview_and_atomic_save_detect_material_changes(self):
        out = self.home / "review.json"
        with patch.object(financial, "CATALOG", (self.sample,)):
            financial.review(self.home)
            self.assertFalse(out.exists())
            self.path.write_bytes(HTML.replace("navigation", "site chrome").encode())
            financial.review(self.home, save=True)
            item = json.loads(out.read_bytes())
            self.assertEqual(item["status"], "review_only")
            self.assertEqual(item["sources"][self.sample.identifier]["permitted_uses"], ["local_review"])
            self.path.write_bytes(HTML.replace("Sample rule", "Different rule").encode())
            with self.assertRaisesRegex(IngestionError, "Content changed"):
                financial.review(self.home, save=True)
            self.assertEqual(json.loads(out.read_bytes()), {"status": "unavailable"})

    def test_missing_or_unapproved_source_blocks_partial_snapshot(self):
        for other in (self.va, replace(self.va, reviewed_sha256=None),
                      replace(self.va, classification="public-training"),
                      replace(self.va, permitted_uses=("local_review", "hosted_index"))):
            with patch.object(financial, "CATALOG", (self.sample, other)), self.assertRaises(IngestionError):
                financial.review(self.home, save=True)
            self.assertNotIn("sources", json.loads((self.home / "review.json").read_bytes()))

    def test_external_catalog_is_separate_from_training(self):
        docs = read_manifest(LIBRARY).documents
        self.assertEqual(len(docs), 14)
        self.assertFalse({d.document_id for d in docs} & {r.identifier for r in financial.CATALOG})
        self.assertFalse(financial.HOME.is_relative_to(SNAPSHOT.parent))
        self.assertTrue(self.va.historical)
        self.assertEqual(self.va.edition, "2017-06-09")
        for ref in financial.CATALOG:
            self.assertRegex(ref.reviewed_sha256, "^[a-f0-9]{64}$")
            self.assertEqual(ref.permitted_uses, ("local_review",))
            self.assertEqual(ref.classification, "financial-reference")
