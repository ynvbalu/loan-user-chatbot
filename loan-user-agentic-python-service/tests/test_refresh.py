"""Disposable policy revisions, deterministic embeddings and an in-memory point store."""

import json
import os
import unittest
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from src.rag import embeddings, refresh, revisions, search
from src.rag.chunking import Budget, build_chunks
from src.rag.refresh import offline_encoder
from src.rag.ingestion import IngestionError, ingest, publish_snapshot
from src.rag.mistral_embeddings import DIMENSIONS, MODEL, EmbeddingError
from src.rag.vector_store import CollectionInfo, VectorStoreError

VERSION = "mistral-embed-2312"


class Encoder:
    name = "test"

    def encode_ordinary(self, value):
        return list(value)

    def decode_with_offsets(self, tokens):
        return "".join(tokens), list(range(len(tokens)))


def vector(text):
    return [float(x) for x in sha256(text.encode()).digest()] + [0.0] * (DIMENSIONS - 32)


class Store:
    def __init__(self, spec):
        self.spec = spec
        self.points = {}
        self.created = self.interrupt = False

    def inspect(self):
        if self.created:
            return CollectionInfo(DIMENSIONS, "cosine", self.spec.metadata, True, len(self.points))

    def create(self):
        self.created = True

    def scan(self):
        return iter(self.points.values())

    def insert_missing(self, points):
        for point in points:
            if point.id in self.points:
                raise AssertionError("duplicate insert")
            self.points[point.id] = point
            if self.interrupt:
                raise VectorStoreError("interrupted")


class RefreshTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.home / "library"
        (self.root / "guides").mkdir(parents=True)
        self.enterContext(patch.object(refresh, "offline_encoder", return_value=Encoder()))
        self.enterContext(patch.object(embeddings, "embedding_key", return_value="offline"))
        self.connect = self.enterContext(patch.object(refresh, "connect", side_effect=self.store))
        self.stores, self.calls = {}, []
        self.interrupt = False
        self.model = VERSION
        self.write()
        self.seed()

    def write(self, texts=("Rule one", "Rule two"), *, department="Loans", heading="Coverage"):
        sections = {str(i): heading for i in range(1, len(texts) + 1)}
        content = "TEST-001 v1.0 Sample 2026-01-01\n" + "".join(
            f"## {i:02} {heading}\n{text}\n" for i, text in enumerate(texts, 1))
        (self.root / "guides/sample.md").write_bytes(content.encode())
        doc = dict(document_id="TEST-001", version="1.0", title="Sample", department=department,
                   language="en", classification="public-training", basis="demo", effective_from="2026-01-01",
                   effective_until=None, status="active", path="guides/sample.md", format="md",
                   sha256=sha256(content.encode()).hexdigest(), sections=sections)
        publish_snapshot(self.root / "manifest.json", dict(schema_version=1, collection="Test",
                                                          as_of="2026-12-13", documents=[doc]))

    def seed(self, model=VERSION):
        build = build_chunks(ingest(self.root), Budget(), Encoder())
        manifest, chunks = embeddings.describe(build)
        rows = [dict(embeddings.metadata(c), embedding=vector(c["prefix"] + c["text"])) for c in chunks]
        publish_snapshot(self.home / "chunks.json", build)
        publish_snapshot(self.home / "embeddings.json", dict(status="ready", manifest=manifest,
                         returned_model=model, prompt_tokens=20, active=rows, archived=[]))

    @contextmanager
    def store(self, *, spec, transport):
        self.assertNotEqual(spec.name, "loan_policies")
        store = self.stores.setdefault(spec.name, Store(spec))
        store.interrupt = self.interrupt
        yield store

    def respond(self, request):
        self.assertEqual(json.loads(request.content)["model"], VERSION)
        inputs = json.loads(request.content)["input"]
        self.calls.append(inputs)
        rows = [dict(index=i, embedding=vector(text)) for i, text in enumerate(inputs)]
        return httpx.Response(200, json=dict(model=self.model, data=rows, usage={"prompt_tokens": 4}))

    def run_refresh(self, plan=None):
        return refresh.run(home=self.home, root=self.root, apply=plan,
                           mistral_transport=httpx.MockTransport(self.respond))

    def apply(self):
        return self.run_refresh(self.run_refresh()["plan_id"])

    def test_preview_read_only_and_idempotent_noop(self):
        before = set(self.home.rglob("*"))
        with patch.object(refresh, "publish_snapshot") as publish:
            plan = self.run_refresh()
            self.assertEqual(before, set(self.home.rglob("*")))
            self.assertEqual(plan["inputs_to_embed"], 0)
            self.assertEqual(self.run_refresh(plan["plan_id"])["submitted"], 0)
            publish.assert_not_called()
        self.connect.assert_not_called()
        self.assertFalse(self.calls)

    def test_edit_matches_clean_vectors_and_pins_search(self):
        self.write(("Rule one", "Changed", "Another"))
        plan = self.run_refresh()
        self.assertEqual(plan["inputs_to_embed"], 2)
        self.assertEqual(plan["documents"]["changed"], 1)
        self.assertEqual(plan["passages"]["changed"], 1)
        self.assertEqual(plan["passages"]["added"], 1)
        self.assertEqual(plan["passages"]["metadata_only"], 1)
        self.assertGreater(plan["estimated_reference_tokens"], 0)
        result = self.run_refresh(plan["plan_id"])
        self.assertEqual(len(self.calls), plan["estimated_batches"])
        self.assertNotIn("Rule one", str(self.calls))
        self.assertEqual(result["submitted"], 3)
        with patch.object(revisions, "HOME", self.home), patch.object(embeddings, "ingest", return_value=ingest(self.root)), \
                patch.object(embeddings.tiktoken, "get_encoding", return_value=Encoder()):
            scope = search.prepare_scope("What changed?", None)
        self.assertEqual(scope.revision, result["target_revision"])
        self.assertEqual(scope.points, self.stores[revisions.collection(scope.revision).name].points)
        for point in scope.points.values():
            c = scope.chunks[point.payload["chunk_id"]]
            self.assertEqual(point.vector, vector(c["prefix"] + c["text"]))
        self.assertEqual(self.apply()["submitted"], 0)
        self.assertEqual(self.connect.call_count, 1)

    def test_metadata_and_retirement_use_no_embeddings_then_restore_legacy(self):
        self.seed(MODEL)
        self.write(("Rule one",), department="Servicing")
        result = self.apply()
        self.assertEqual(result["passages"]["retired"], 1)
        self.assertEqual(result["submitted"], 1)
        self.assertEqual(result["inputs_to_embed"], 0)
        first = result["active_revision"]
        self.write()
        self.assertEqual(self.apply()["submitted"], 2)
        self.write(("Rule one",), department="Servicing")
        self.assertEqual(self.apply()["submitted"], 0)
        self.assertEqual(revisions.active_revision(self.home), first)
        self.assertFalse(self.calls)

    def test_alias_cannot_mix_revisions_and_prefix_is_embedded(self):
        self.seed(MODEL)
        self.write(("Rule one", "Changed"))
        plan = self.run_refresh()
        self.assertEqual(plan["full_rebuild_reason"], "unversioned_model")
        self.assertEqual(plan["inputs_to_embed"], 2)
        self.write(heading="Capacity")
        self.assertEqual(self.run_refresh()["inputs_to_embed"], 2)
        with self.assertRaises(EmbeddingError):
            self.run_refresh(plan["plan_id"])
        self.connect.assert_not_called()

    def test_legacy_rebuild_pins_once_then_only_embeds_novel_inputs(self):
        self.seed(MODEL)
        self.write(("Rule one", "Rule two", "Third"))
        plan = self.run_refresh()
        self.assertEqual((plan["source_model"], plan["target_model"]), (MODEL, VERSION))
        self.assertEqual((plan["inputs_to_embed"], plan["full_rebuild_reason"]), (3, "unversioned_model"))
        self.model = MODEL
        with self.assertRaisesRegex(EmbeddingError, "model changed"):
            self.run_refresh(plan["plan_id"])
        self.assertIsNone(revisions.active_revision(self.home))
        self.assertFalse(list(self.home.rglob("*.partial.json")))
        self.model = VERSION
        self.apply()
        self.calls.clear()
        self.write(("Rule one", "Rule two", "Third", "Fourth"))
        report = self.apply()
        self.assertEqual((report["source_model"], report["target_model"]), (VERSION, VERSION))
        self.assertEqual((report["reusable_passages"], report["inputs_to_embed"]), (3, 1))
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(self.calls[0][0].endswith("Fourth"))

    def test_model_drift_and_bad_baseline_fail_closed(self):
        self.write(("Rule one", "Changed"))
        self.model = MODEL
        with self.assertRaises(EmbeddingError):
            self.apply()
        self.assertIsNone(revisions.active_revision(self.home))
        (self.home / "embeddings.json").write_text("{}")
        with self.assertRaises(EmbeddingError):
            self.run_refresh()

    def test_missing_file_is_not_a_removal(self):
        (self.root / "guides/sample.md").unlink()
        with self.assertRaises(IngestionError):
            self.run_refresh()
        self.connect.assert_not_called()

    def test_partial_staging_resumes_without_billing_or_duplicate_writes(self):
        self.write(("Rule one", "Changed"))
        self.interrupt = True
        with self.assertRaises(VectorStoreError):
            self.apply()
        self.assertIsNone(revisions.active_revision(self.home))
        self.interrupt = False
        self.assertEqual(self.apply()["submitted"], 1)
        self.assertEqual(len(self.calls), 1)

    def test_duplicate_inputs_keep_distinct_points(self):
        self.write(("Rule one", "Changed"))
        build = build_chunks(ingest(self.root), Budget(), Encoder())
        rows = build["strategies"]["section_aware"]["active"]
        rows.append(dict(rows[1], start=200, chunk_id="continuation"))
        with patch.object(refresh, "build_chunks", return_value=build):
            result = self.apply()
        self.assertEqual((result["inputs_to_embed"], result["submitted"]), (1, 3))
        self.assertEqual(len(self.calls), 1)

    def test_interrupted_embedding_checkpoint_is_verified(self):
        self.write(("New", "Also new"))
        original = self.respond

        def fail_second(request):
            if self.calls:
                raise httpx.ReadTimeout("simulated")
            return original(request)

        with patch.object(self, "respond", side_effect=fail_second), self.assertRaises(EmbeddingError):
            self.apply()
        plan = self.run_refresh()
        self.assertEqual((plan["checkpoint_inputs"], plan["inputs_to_embed"]), (1, 1))
        path = next(self.home.rglob("*.partial.json"))
        data = path.read_bytes()
        path.write_bytes(data.replace(b'"prompt_tokens": 4', b'"prompt_tokens": 5'))
        with self.assertRaises(EmbeddingError):
            self.run_refresh()
        path.write_bytes(data)
        self.run_refresh(plan["plan_id"])
        self.assertEqual(len(self.calls), 2)

    def test_archived_rows_are_excluded_from_current_search(self):
        self.write(("Updated",))
        manifest = json.loads((self.root / "manifest.json").read_bytes())
        active = manifest["documents"][0]
        history = self.root / "historical"
        history.mkdir()
        old = b"TEST-001 v0.9 Sample 2025-01-01\n## 01 Coverage\nOld rule"
        (history / "old.md").write_bytes(old)
        manifest["documents"].append(dict(active, version="0.9", path="historical/old.md",
                                          status="archived", effective_from="2025-01-01",
                                          effective_until="2026-01-01", sha256=sha256(old).hexdigest()))
        publish_snapshot(self.root / "manifest.json", manifest)
        self.apply()
        with patch.object(revisions, "HOME", self.home), patch.object(embeddings, "ingest", return_value=ingest(self.root)), \
                patch.object(embeddings.tiktoken, "get_encoding", return_value=Encoder()):
            current = search.prepare_scope("Coverage?", None)
            past = search.prepare_scope("Coverage?", "2025-06-01")
        self.assertEqual([c["text"] for c in current.chunks.values()], ["Updated"])
        self.assertEqual([c["text"] for c in past.chunks.values()], ["Old rule"])

    def test_concurrent_apply_blocked(self):
        self.write(("Updated",))
        with refresh._writer(self.home), self.assertRaises(EmbeddingError):
            self.apply()
        self.connect.assert_not_called()

    def test_checksum_blocks_changed_finite_vector_and_invalid_pointer(self):
        self.write(("Updated",))
        revision = self.apply()["active_revision"]
        path = revisions.folder(self.home, revision) / "embeddings.json"
        bundle = json.loads(path.read_bytes())
        bundle["active"][0]["embedding"][0] += 1
        publish_snapshot(path, bundle)
        with self.assertRaises(EmbeddingError):
            self.run_refresh()
        publish_snapshot(self.home / "active.json", {"revision": "../escape"})
        with self.assertRaises(EmbeddingError):
            self.run_refresh()

    def test_source_edit_during_staging_keeps_active_pointer(self):
        self.write(("Updated",))
        original = self.respond

        def changed(request):
            self.write(("Changed mid-flight",))
            return original(request)

        with patch.object(self, "respond", side_effect=changed), self.assertRaises(EmbeddingError):
            self.apply()
        self.assertIsNone(revisions.active_revision(self.home))

    def test_offline_tokenizer_missing_does_not_fetch(self):
        with patch.dict(os.environ, TIKTOKEN_CACHE_DIR=str(self.home)), \
                patch.object(refresh.tiktoken, "get_encoding") as get:
            with self.assertRaises(EmbeddingError):
                offline_encoder()
            get.assert_not_called()
