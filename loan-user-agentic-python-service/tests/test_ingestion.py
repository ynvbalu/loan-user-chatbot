"""Offline ingestion checks using the reviewed library and isolated file copies."""

import hashlib
import json
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from pypdf import PdfWriter

from src.rag.ingestion import LIBRARY, IngestionError, _sections, ingest, refresh


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class LibraryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = ingest()

    def test_current_and_historical_revisions_are_separate(self):
        current = self.snapshot["active"]
        history = self.snapshot["archived"]
        self.assertEqual(len(current), 12)
        self.assertEqual(set(history), {"SLA-009@1.0", "LOAN-POL-001@1.0"})
        self.assertFalse(current.keys() & history.keys())
        self.assertEqual(self.snapshot["as_of"], "2026-12-13")
        self.assertEqual(current["SLA-009@2.0"]["effective_from"], "2026-12-01")
        self.assertEqual(history["SLA-009@1.0"]["effective_until"], "2026-12-01")

    def test_every_evidence_anchor_survives_in_its_own_section(self):
        documents = self.snapshot["active"] | self.snapshot["archived"]
        answers = read(LIBRARY.parent / "evaluation" / "expected_evidence.json")
        for case, answer in answers.items():
            for ref in answer["evidence"]:
                key = f'{ref["document_id"]}@{ref["version"]}'
                with self.subTest(case=case, revision=key, section=ref["section"]):
                    sections = documents[key]["sections"]
                    matches = [s for s in sections if s["section"] == ref["section"]]
                    self.assertEqual(len(matches), 1)
                    self.assertEqual(matches[0]["page"], ref.get("page"))
                    self.assertIn(ref["anchor"], " ".join(matches[0]["text"].split()))

    def test_rows_and_identifiers_stay_readable(self):
        docs = self.snapshot["active"]
        matrix = docs["AUTH-007@1.0"]["sections"][0]
        self.assertEqual(matrix["heading"], "Standard review limits")
        self.assertIn("Senior loan officer 350,000 Standard or elevated risk",
                      matrix["text"].splitlines())
        guide = docs["LOAN-API-002@1.0"]["sections"]
        self.assertIn('"requireSourceOoo": true', guide[4]["text"])
        self.assertIn("| Agreed scope | Loan 42 only, from Alex to Linda |",
                      guide[7]["text"].splitlines())

    def test_workload_pdf_and_markdown_preserve_order_headers_and_note_markers(self):
        page = self.snapshot["active"]["LOAD-010@1.0"]["sections"][0]
        self.assertEqual((page["section"], page["page"]), ("1", 2))
        self.assertEqual(page["text"].splitlines()[2:6], [
            "Coverage role Maximum active Example free capacity",
            "Loan officer 20 loans 18 active leaves 2 slots",
            "Senior loan officer 30 loans 24 active leaves 6 slots",
            "Operations lead 12 loans 12 active leaves 0 slots",
        ])
        doc = SimpleNamespace(document_id="LOAD-900", version="1.0", title="Training", format="md",
                              effective_from=date(2026, 11, 1), sections={"1": "Limits"}, section_pages=None)
        header = "| Role | Maximum active |\n| --- | --- |"
        table = (f"{header}\n| Loan officer | 14 loans |\n{header}\n| Senior loan officer | 32 loans* |\n"
                 "* During an outage, reduce this limit to 24 active loans.")
        section, = _sections(doc, [f"LOAD-900 v1.0 Training 2026-11-01\n## 01 Limits\n{table}"])
        self.assertEqual(section, {"section": "1", "page": None, "heading": "Limits", "text": table})


class RefreshTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.output = self.root / "out" / "snapshot.json"
        self.manifest = read(LIBRARY / "manifest.json")
        self.sources = self.manifest.pop("documents")
        self.docs = self.manifest["documents"] = []
        self.guide = self.include("CHAT-004")
        self.path = self.root / self.guide["path"]

    def include(self, code, version="1.0"):
        doc = next(d for d in self.sources if d["document_id"] == code and d["version"] == version)
        path = self.root / doc["path"]
        path.parent.mkdir(exist_ok=True)
        path.write_bytes((LIBRARY / doc["path"]).read_bytes())
        self.docs.append(doc)
        return doc

    def run_refresh(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        return refresh(self.root, self.output)

    def test_add_edit_remove_and_repeat_are_deterministic(self):
        (self.root / "guides" / "unlisted.md").write_text("excluded", encoding="utf-8")
        self.assertEqual(self.run_refresh()["added"], 1)
        first = self.output.read_bytes()
        self.assertNotIn(b"excluded", first)
        text = self.path.read_bytes().replace(b"\r\n", b"\n")
        self.path.write_bytes(text.replace(b"\n", b"\r\n"))
        self.assertEqual(self.run_refresh()["changed"], 0)
        self.assertEqual(self.output.read_bytes(), first)

        updated = text + b"\nReviewed example.\n"
        self.path.write_bytes(updated)
        self.guide["sha256"] = hashlib.sha256(updated).hexdigest()
        self.include("OPS-006")
        report = self.run_refresh()
        self.assertEqual((report["added"], report["changed"], report["removed"]), (1, 1, 0))
        self.assertIn(b"Reviewed example.", self.output.read_bytes())
        self.docs.remove(self.guide)
        self.path.unlink()
        self.assertEqual(self.run_refresh()["removed"], 1)
        self.assertEqual(list(read(self.output)["active"]), ["OPS-006@1.0"])

    def test_missing_or_tampered_source_invalidates_prior_evidence(self):
        self.run_refresh()
        self.include("OPS-006")
        original = self.path.read_bytes()
        self.path.write_bytes(b"unreviewed")
        with self.assertRaisesRegex(IngestionError, "checksum"):
            self.run_refresh()
        self.assertEqual(read(self.output), {"status": "unavailable"})
        self.path.unlink()
        with self.assertRaisesRegex(IngestionError, "Missing"):
            self.run_refresh()
        self.path.write_bytes(original)
        self.assertEqual(self.run_refresh()["active"], 2)

    def test_superseded_edition_leaves_current_results(self):
        prior = self.include("SLA-009")
        self.docs.remove(self.guide)
        self.manifest["as_of"] = "2026-11-30"
        prior["status"] = "active"
        path = self.root / prior["path"]
        original = prior["path"]
        prior["path"] = "policies/previous.pdf"
        (self.root / "policies").mkdir()
        (self.root / prior["path"]).write_bytes(path.read_bytes())
        self.assertEqual(self.run_refresh()["active"], 1)
        prior.update(status="archived", path=original)
        self.manifest["as_of"] = "2026-12-01"
        self.include("SLA-009", "2.0")
        self.assertEqual(self.run_refresh()["changed"], 1)
        snapshot = read(self.output)
        self.assertEqual(list(snapshot["active"]), ["SLA-009@2.0"])
        self.assertEqual(list(snapshot["archived"]), ["SLA-009@1.0"])

    def test_reject_bad_scope_dates_and_paths(self):
        for name, value in (
            ("path", "../evaluation/questions.json"), ("path", "guides/../unlisted.md"),
            ("path", "guides/file.md:stream.md"), ("path", "policies/current.md"),
            ("classification", "private"), ("department", " "), ("sha256", "bad"),
            ("effective_from", 0), ("effective_from", "2027-01-01"), ("effective_until", "2026-12-01"),
            ("status", "archived"), ("version", "1.00"),
        ):
            with self.subTest(field=name, value=value), patch.dict(self.guide, {name: value}):
                with self.assertRaises(IngestionError):
                    self.run_refresh()

    def test_reject_duplicate_and_overlapping_revisions(self):
        self.docs.append(self.guide.copy())
        with self.assertRaisesRegex(IngestionError, "Duplicate"):
            self.run_refresh()
        self.docs[1].update(version="2.0", path="guides/alternative.md")
        with self.assertRaisesRegex(IngestionError, "Overlapping"):
            self.run_refresh()

    def test_reject_corrupted_or_ambiguous_manifest(self):
        for raw in ("{", '{"schema_version":1,"schema_version":1}', "{}"):
            (self.root / "manifest.json").write_text(raw, encoding="utf-8")
            with self.assertRaises(IngestionError):
                refresh(self.root, self.output)
            self.assertEqual(read(self.output), {"status": "unavailable"})

    def test_reject_invalid_sections_and_encoding_even_with_matching_hash(self):
        original = self.path.read_bytes()
        for data in (b"\xff", original + b"\n## 01 Intent and scope\n",
                     original.replace(b"## 01", b"## 11"), original + b"\x00"):
            self.path.write_bytes(data)
            self.guide["sha256"] = hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()
            with self.assertRaises(IngestionError):
                self.run_refresh()

    def test_failed_replace_preserves_complete_file_and_removes_temporary(self):
        self.run_refresh()
        original = self.output.read_bytes()
        self.include("OPS-006")
        with patch.object(Path, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.run_refresh()
        self.assertEqual(self.output.read_bytes(), original)
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    def test_reject_incorrect_pdf_locations(self):
        doc = self.include("AUTH-007")
        for page in (1, 9, 0):
            with self.subTest(page=page), patch.dict(doc["section_pages"], {"1": page}):
                with self.assertRaises(IngestionError):
                    self.run_refresh()

    def test_reject_unreadable_and_image_only_pdf(self):
        doc = self.include("SLA-009")
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=300)
        blank = BytesIO()
        writer.write(blank)
        for data in (b"not a PDF", b"%PDF-1.7\nbroken", blank.getvalue()):
            (self.root / doc["path"]).write_bytes(data)
            doc["sha256"] = hashlib.sha256(data).hexdigest()
            with self.assertRaises(IngestionError):
                self.run_refresh()
            self.assertEqual(read(self.output), {"status": "unavailable"})


if __name__ == "__main__":
    unittest.main()
