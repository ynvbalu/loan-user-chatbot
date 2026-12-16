"""Reconcile a disposable, simulated cloud index without live API calls."""

import json
import math
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

import httpx

from src.rag import embeddings, indexing
from src.rag.mistral_embeddings import DIMENSIONS, MODEL, EmbeddingError
from src.rag.qdrant import POLICIES
from src.rag.vector_store import VectorStoreError

PREFIX = "/collections/loan_policies"


def sample_data():
    manifest = {
        "model": MODEL, "provider": "mistral", "source_sha256": "a" * 64,
        "chunking_version": 1, "strategy": "section_aware", "as_of": "2026-12-13", "dimensions": DIMENSIONS,
    }
    chunks = [
        {
            "chunk_id": f"{i:064x}", "status": "active" if i < 32 else "archived",
            "document_id": "TEST-001", "section": str(i + 1), "version": "1.0",
            "page": 2, "text": "private local body", "prefix": "local prefix",
            "classification": "public-training", "strategy": "section_aware",
        }
        for i in range(33)
    ]
    rows = [
        dict(embeddings.metadata(c), embedding=[i + 1, 2] + [0.0] * (DIMENSIONS - 2))
        for i, c in enumerate(chunks)
    ]
    bundle = {
        "manifest": manifest, "returned_model": MODEL, "status": "ready",
        "active": rows[:32], "archived": rows[32:], "prompt_tokens": 500,
    }
    return manifest, chunks, bundle


class BundleTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(indexing, "active_revision", return_value=None))
        self.path = Path(self.enterContext(TemporaryDirectory())) / "embeddings.json"
        manifest, chunks, self.data = sample_data()
        self.enterContext(patch.object(embeddings, "prepare", return_value=(manifest, chunks)))

    def test_require_complete_current_revision_before_connecting(self):
        with self.assertRaises(EmbeddingError):
            embeddings.load_complete(self.path)
        for change in (
            {"status": "partial", "archived": []},
            {"returned_model": "unrelated"},
            {"manifest": dict(self.data["manifest"], source_sha256="old")},
            {"archived": [self.data["active"][0]]},
            {"archived": [dict(self.data["archived"][0], embedding=[0] * DIMENSIONS)]},
        ):
            self.path.write_text(json.dumps(dict(self.data, **change)), encoding="utf-8")
            with self.assertRaises(EmbeddingError):
                embeddings.load_complete(self.path)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")
        self.assertEqual(embeddings.load_complete(self.path), self.data)

    def test_reject_partial_filename_and_stop_before_network(self):
        partial = self.path.with_suffix(".partial.json")
        partial.write_text(json.dumps(self.data), encoding="utf-8")
        with patch.object(indexing, "connect") as connect, patch.object(
            indexing, "load_complete", side_effect=lambda: embeddings.load_complete(partial)
        ):
            with self.assertRaises(EmbeddingError):
                indexing.run(apply=True)
            connect.assert_not_called()


class IndexTest(unittest.TestCase):
    def setUp(self):
        self.active = self.enterContext(patch.object(indexing, "active_revision", return_value=None))
        self.bundle = sample_data()[2]
        self.enterContext(patch.object(indexing, "load_complete", return_value=self.bundle))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch("src.rag.qdrant.dotenv_values", return_value={
            "QDRANT_URL": "https://example.region.cloud.qdrant.io:6333",
            "QDRANT_API_KEY": "offline-test",
        }))
        self.rows = {}
        self.batches = []
        self.server_version = "1.20.3"
        self.fail_batch = 0
        self.invalid_cursor = False
        self.drop_writes = False
        self.lose_reply = False

    def test_legacy_command_cannot_write_after_activation(self):
        self.active.return_value = "a" * 64
        with patch.object(indexing, "connect") as connect, self.assertRaises(EmbeddingError):
            indexing.run(apply=True)
        connect.assert_not_called()

    def handler(self, request):
        path = request.url.path
        if request.method == "GET":
            if path == "/":
                return httpx.Response(200, json={"version": self.server_version})
            self.assertEqual(path, PREFIX)
            result = {"status": "green", "points_count": len(self.rows), "config": {
                "metadata": POLICIES.metadata,
                "params": {"vectors": {"size": DIMENSIONS, "distance": "Cosine"}},
            }}
        elif request.method == "POST":
            self.assertEqual(path, PREFIX + "/points/scroll")
            body = json.loads(request.content)
            self.assertTrue(body["with_vector"] and body["with_payload"])
            keys = sorted(self.rows)
            start = keys.index(body["offset"]) if "offset" in body else 0
            end = start + body["limit"]
            result = {
                "points": [self.rows[key] for key in keys[start:end]],
                "next_page_offset": keys[end] if end < len(keys) else None,
            }
            if self.invalid_cursor:
                result["next_page_offset"] = keys[0]
        else:
            self.assertEqual((request.method, path), ("PUT", PREFIX + "/points"))
            self.assertEqual(request.url.params["wait"], "true")
            body = json.loads(request.content)
            self.assertEqual(body["update_mode"], "insert_only")
            self.assertNotIn(b"private local body", request.content)
            self.assertNotIn(b"local prefix", request.content)
            self.batches.append(len(body["points"]))
            if len(self.batches) == self.fail_batch:
                return httpx.Response(503, text="sensitive")
            for point in body["points"]:
                self.assertEqual(UUID(point["id"]).version, 5)
                norm = math.hypot(*point["vector"])
                point["vector"] = [x / norm for x in point["vector"]]
                if not self.drop_writes:
                    self.rows.setdefault(point["id"], point)
            if self.lose_reply:
                raise httpx.ReadTimeout("sensitive")
            result = {"status": "completed"}
        return httpx.Response(200, json={"status": "ok", "result": result})

    def execute(self, apply=True):
        return indexing.run(apply=apply, transport=httpx.MockTransport(self.handler))

    def test_preview_insert_verify_paginate_and_repeat(self):
        preview = self.execute(False)
        self.assertEqual(preview["missing"], 33)
        self.assertFalse(self.batches)
        report = self.execute()
        self.assertEqual(self.batches, [32, 1])
        self.assertEqual(report["verified"], 33)
        self.assertTrue(report["complete"])
        self.assertEqual(self.execute()["submitted"], 0)
        self.assertEqual(self.batches, [32, 1])
        archived = [p["payload"] for p in self.rows.values() if p["payload"]["status"] == "archived"]
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0]["chunk_id"], self.bundle["archived"][0]["chunk_id"])
        self.assertEqual(archived[0]["returned_model"], MODEL)
        self.assertEqual(archived[0]["page"], 2)

    def test_unready_or_mismatched_bundle_cannot_write(self):
        with patch.dict(self.bundle, status="partial"), self.assertRaises(EmbeddingError):
            self.execute()
        for change in ({"model": "other"}, {"dimensions": 384}, {"strategy": "fixed"},
                       {"provider": "other"}, {"chunking_version": 2}):
            with patch.dict(self.bundle["manifest"], change), self.assertRaises(VectorStoreError):
                self.execute()
        self.assertFalse(self.batches)

    def test_interruption_resumes_from_remote_state(self):
        self.fail_batch = 2
        with self.assertRaisesRegex(VectorStoreError, "503"):
            self.execute()
        self.assertEqual(self.batches, [32, 1])
        self.assertEqual(self.execute(False)["missing"], 1)
        self.assertEqual(self.execute()["verified"], 33)
        self.assertEqual(self.batches, [32, 1, 1])

    def test_lost_reply_does_not_replay_completed_batch(self):
        self.lose_reply = True
        with self.assertRaisesRegex(VectorStoreError, "timed out"):
            self.execute()
        self.assertEqual(self.batches, [32])
        self.lose_reply = False
        self.assertEqual(self.execute()["submitted"], 1)
        self.assertEqual(self.batches, [32, 1])

    def test_conflict_never_replaces_or_deletes_points(self):
        self.execute()
        self.rows.popitem()
        row = next(iter(self.rows.values()))
        for change in (
            {"payload": dict(row["payload"], version="stale")},
            {"vector": [1.0] * DIMENSIONS}, {"vector": [0.0] * DIMENSIONS},
            {"vector": [1.0]}, {"id": str(UUID(int=7))},
        ):
            with patch.dict(row, change), self.assertRaises(VectorStoreError):
                self.execute()
        self.assertEqual(len(self.rows), 32)
        self.assertEqual(self.batches, [32, 1])

    def test_successful_response_alone_does_not_verify_storage(self):
        self.drop_writes = True
        with self.assertRaisesRegex(VectorStoreError, "incomplete"):
            self.execute()

    def test_old_server_blocks_non_insert_only_writes(self):
        self.server_version = "1.16.5"
        with self.assertRaisesRegex(VectorStoreError, "insert-only"):
            self.execute()
        self.assertFalse(self.batches)

    def test_stuck_cursor_fails_closed(self):
        self.execute()
        self.invalid_cursor = True
        with self.assertRaises(VectorStoreError):
            self.execute()
        self.assertEqual(self.batches, [32, 1])


if __name__ == "__main__":
    unittest.main()
