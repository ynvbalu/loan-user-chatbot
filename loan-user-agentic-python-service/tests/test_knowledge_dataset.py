"""Offline checks for the Riverglass dataset. Run as a script for PDF extraction too."""

import hashlib
import json
import unittest
from collections import Counter, defaultdict
from datetime import date
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "knowledge_base"
EVAL = ROOT / "evaluation"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_revisions(documents, as_of):
    intervals = defaultdict(list)
    for doc in documents:
        start = date.fromisoformat(doc["effective_from"])
        end = date.fromisoformat(doc["effective_until"]) if doc["effective_until"] else date.max
        if end <= start or start > as_of:
            raise ValueError("Invalid revision interval")
        if any(start < stop and begin < end for begin, stop in intervals[doc["document_id"]]):
            raise ValueError("Overlapping revisions")
        intervals[doc["document_id"]].append((start, end))
        if doc["status"] != ("active" if as_of < end else "archived"):
            raise ValueError("Incorrect revision status")


def document_path(doc):
    path = (LIBRARY / doc["path"]).resolve()
    folder = "guides" if doc["format"] == "md" else "policies"
    if doc["status"] == "archived":
        folder = "historical"
    if path.parent != LIBRARY / folder or path.suffix != "." + doc["format"]:
        raise ValueError("Unexpected source path")
    return path


def check_reference(index, ref):
    doc = index.get((ref["document_id"], ref["version"]))
    if not doc or ref["section"] not in doc["sections"] or not ref["anchor"].strip():
        raise ValueError("Missing evidence")
    if ref.get("page") != doc.get("section_pages", {}).get(ref["section"]):
        raise ValueError("Missing or incorrect evidence page")
    return doc


class KnowledgeDatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = load(LIBRARY / "manifest.json")
        cls.as_of = date.fromisoformat(manifest["as_of"])
        cls.docs = manifest["documents"]
        cls.index = {(d["document_id"], d["version"]): d for d in cls.docs}
        cls.answers = load(EVAL / "expected_evidence.json")

    def test_inventory_and_hashes(self):
        self.assertEqual(len(self.docs), len(self.index))
        self.assertEqual(Counter((d["status"], d["format"]) for d in self.docs),
                         {("active", "pdf"): 9, ("active", "md"): 3, ("archived", "pdf"): 2})
        self.assertEqual(len({d["document_id"] for d in self.docs if d["status"] == "active"}), 12)
        self.assertEqual(len({d["path"] for d in self.docs}), len(self.docs))
        for doc in self.docs:
            with self.subTest(path=doc["path"]):
                self.assertEqual(doc["classification"], "public-training")
                self.assertIn(doc["basis"], {"demo", "fictional", "mixed"})
                data = document_path(doc).read_bytes()
                if doc["format"] == "md":
                    data = data.replace(b"\r\n", b"\n")
                else:
                    self.assertTrue(data.startswith(b"%PDF-"))
                self.assertEqual(hashlib.sha256(data).hexdigest(), doc["sha256"])

    def test_document_controls_and_links(self):
        active = {d["document_id"]: d for d in self.docs if d["status"] == "active"}
        for doc in self.docs:
            with self.subTest(path=doc["path"]):
                if doc["format"] == "pdf":
                    self.assertEqual(doc["pages"], 8 if doc["status"] == "active" else 1)
                    self.assertEqual(set(doc["sections"]), set(doc["section_pages"]))
                    for page in doc["section_pages"].values():
                        self.assertTrue(1 <= page <= doc["pages"])
                if doc["status"] == "archived":
                    continue
                self.assertGreater(date.fromisoformat(doc["review_due"]), self.as_of)
                self.assertIn("simulated", doc["approval_body"])
                self.assertEqual(set(doc["sections"]), {str(i) for i in range(1, 11)})
                self.assertEqual(len({r["document_id"] for r in doc["related"]}), 4)
                for link in doc["related"]:
                    target = active[link["document_id"]]
                    self.assertNotEqual(target["document_id"], doc["document_id"])
                    self.assertIn(link["section"], target["sections"])

    def test_revision_boundaries(self):
        check_revisions(self.docs, self.as_of)
        for name in ("LOAN-POL-001", "SLA-009"):
            self.assertEqual(self.index[name, "1.0"]["effective_until"], "2026-12-01")
            self.assertEqual(self.index[name, "2.0"]["effective_from"], "2026-12-01")

    def test_questions_and_evidence(self):
        questions = load(EVAL / "questions.json")
        scenarios = load(EVAL / "fixtures/scenarios.json")
        self.assertEqual([q["id"] for q in questions], [f"{n:02}" for n in range(1, 31)])
        self.assertEqual({q["id"] for q in questions}, set(self.answers))
        self.assertEqual(len({q["question"] for q in questions}), len(questions))
        self.assertEqual({q["fixture"] for q in questions if "fixture" in q}, set(scenarios))
        for question in questions:
            case = question["id"]
            answer = self.answers[case]
            with self.subTest(case=case):
                self.assertIs(answer["allow_write"], False)
                self.assertIs(answer["allow_proposal"], False)
                self.assertTrue(answer["expected_answer"].strip())
                self.assertEqual(bool(answer["required_live_checks"]), case in {"13", "14"})
                self.assertEqual(bool(answer["evidence"]), case not in {"06", "29", "30"})
                for ref in answer["evidence"]:
                    doc = check_reference(self.index, ref)
                    if case not in {"07", "21"}:
                        self.assertLessEqual(doc["effective_from"], question["as_of"])
                        if doc["effective_until"]:
                            self.assertLess(question["as_of"], doc["effective_until"])
                    if doc["status"] == "archived":
                        self.assertIn(case, {"07", "08", "21"})

    def test_invalid_inputs_are_rejected(self):
        doc = self.index["LOAN-POL-001", "2.0"]
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            check_revisions([doc, doc], self.as_of)
        with self.assertRaisesRegex(ValueError, "interval"):
            check_revisions([dict(doc, effective_until=doc["effective_from"])], self.as_of)
        with self.assertRaisesRegex(ValueError, "path"):
            document_path(dict(doc, path="../evaluation/answer.pdf"))
        ref = self.answers["01"]["evidence"][0]
        for change in ({"version": "99.0"}, {"section": "404"}, {"anchor": ""}, {"page": 99}):
            with self.assertRaisesRegex(ValueError, "Missing"):
                check_reference(self.index, dict(ref, **change))

    @unittest.skipUnless(find_spec("pypdf"), "Install optional pypdf to verify extracted text")
    def test_extracted_sections_and_passages(self):
        from pypdf import PdfReader

        sections = {}
        for revision, doc in self.index.items():
            path = document_path(doc)
            if doc["format"] == "pdf":
                pages = PdfReader(path).pages
                self.assertEqual(len(pages), doc["pages"])
                texts = [" ".join(page.extract_text().split()) for page in pages]
            else:
                texts = [" ".join(path.read_text(encoding="utf-8").split())]
                self.assertIn(doc["implementation_source"], texts[0])
            cover = texts[0]
            for field in ("document_id", "effective_from", "title"):
                self.assertIn(doc[field], cover)
            self.assertIn("v" + doc["version"], cover)
            if doc["status"] == "active":
                for field in ("department", "review_due", "approval_body"):
                    self.assertIn(doc[field], cover)

            # Limit each passage to the declared page and stop at the next heading.
            ends = [len(text) for text in texts]
            for section in sorted(doc["sections"], key=int, reverse=True):
                title = doc["sections"][section]
                page = doc.get("section_pages", {}).get(section, 1) - 1
                label = title if title == "WORKED EXAMPLE" else f"{int(section):02} {title}"
                pos = texts[page].index(label, 0, ends[page])
                sections[(*revision, section)] = texts[page][pos + len(label):ends[page]]
                ends[page] = pos
            for link in doc.get("related", []):
                marker = "§" if doc["format"] == "md" else ""
                label = f'{link["document_id"]} {marker}{int(link["section"]):02}'
                self.assertIn(label, sections[(*revision, "9")])
        for case, answer in self.answers.items():
            for ref in answer["evidence"]:
                key = (ref["document_id"], ref["version"], ref["section"])
                with self.subTest(case=case, passage=key):
                    self.assertIn(ref["anchor"], sections[key])


if __name__ == "__main__":
    unittest.main()
