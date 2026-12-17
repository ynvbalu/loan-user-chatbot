import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from src.rag import financial_index as index
from src.rag.mistral_embeddings import EmbeddingBatch
from src.rag.qdrant import POLICIES
from src.rag.vector_store import CollectionInfo


class FinancialIndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.rows = [
            dict(source_id=key, chunk_id=str(i), classification="financial-reference",
                 edition="2017" if i else "2023", authority="historical_manual" if i else "regulation",
                 historical=bool(i), anchor="section", parent_anchors=["title"], url="example",
                 text=f"passage {i}", prefix="section ", token_count=5, heading="private heading")
            for i, key in enumerate(["CFPB", "VA"])
        ]
        self.rows[1]["page"] = 17
        self.data = {"sources": {r["source_id"]: {"chunks": [r]} for r in self.rows}}
        self.save()
        self.patch(index, "REVIEWED", index.digest(self.rows))
        self.patch(index, "offline_encoder", Mock())
        self.patch(index, "build", Mock(return_value=self.data))
        self.patch(index.refresh.embeddings, "embedding_key", Mock(return_value="offline"))
        self.embed = Mock(side_effect=self.batch)
        self.patch(index.refresh, "embed_batch", self.embed)
        self.store = Mock()
        self.store.spec = index.FINANCIAL
        self.info = CollectionInfo(1024, "cosine", index.FINANCIAL.metadata, True, 0)
        self.store.inspect.return_value = self.info
        self.points = []
        self.store.scan.side_effect = lambda: iter(self.points)
        self.store.insert_missing.side_effect = self.points.extend
        self.connect = Mock(return_value=nullcontext(self.store))
        self.patch(index, "connect", self.connect)

    def patch(self, obj, key, value):
        p = patch.object(obj, key, value)
        p.start()
        self.addCleanup(p.stop)

    def save(self):
        (self.home / "chunks.json").write_text(json.dumps(self.data), encoding="utf-8")

    def batch(self, client, key, texts, *, model):
        self.assertEqual(model, "mistral-embed-2312")
        return EmbeddingBatch(model, [[1.0] * 1024 for _ in texts], 5)

    def preview(self):
        return index.run(home=self.home)

    def apply(self):
        return index.run(home=self.home, apply=self.preview()["plan_id"])

    def test_isolation_citations_and_repeat(self):
        self.assertEqual(self.preview()["embedding_requests"], 2)
        self.connect.assert_not_called()
        self.store.inspect.side_effect = [None, self.info, self.info, self.info]
        self.assertEqual(self.apply()["verified"], 2)
        self.store.create.assert_called_once()
        self.assertEqual(self.connect.call_args.kwargs["spec"].name, "loan_financial_references")
        self.assertEqual([call.args[2] for call in self.embed.call_args_list],
                         [["section passage 0"], ["section passage 1"]])
        self.assertTrue(self.points[1].payload["historical"])
        self.assertEqual(self.points[1].payload["page"], 17)
        self.assertFalse(self.points[0].payload["historical"])
        for point in self.points:
            self.assertFalse({"text", "prefix", "heading"} & point.payload.keys())
        self.assertEqual(index.run(home=self.home, verify=True)["verified"], 2)
        self.assertEqual(self.apply()["submitted"], 0)
        self.assertEqual(self.embed.call_count, 2)
        self.store.insert_missing.assert_called_once()

    def test_changed_plan_snapshot_or_review_blocks_network(self):
        with self.assertRaises(index.EmbeddingError):
            index.run(home=self.home, apply="stale")
        self.rows[0]["text"] = "changed"
        with self.assertRaises(index.IngestionError):
            self.preview()
        self.save()
        with self.assertRaises(index.IngestionError):
            self.preview()
        self.connect.assert_not_called()

    def test_training_and_incompatible_collection_block_spending(self):
        self.store.spec = POLICIES
        with self.assertRaises(index.VectorStoreError):
            self.apply()
        self.store.spec = index.FINANCIAL
        self.store.inspect.return_value = CollectionInfo(1024, "cosine", {}, True, 0)
        with self.assertRaises(index.VectorStoreError):
            self.apply()
        self.embed.assert_not_called()
        self.store.insert_missing.assert_not_called()

    def test_checkpoint_resume_and_partial_insert(self):
        self.embed.side_effect = [self.batch(None, None, ["first"], model=index.PINNED_MODEL),
                                  index.EmbeddingError("interrupted")]
        with self.assertRaises(index.EmbeddingError):
            self.apply()
        self.store.insert_missing.assert_not_called()
        with self.assertRaises(index.EmbeddingError):
            index.search_snapshot(self.home)
        self.assertEqual(self.preview()["embedding_requests"], 1)
        self.embed.side_effect = self.batch
        self.store.insert_missing.side_effect = lambda points: self.points.append(points[0])
        with self.assertRaises(index.VectorStoreError):
            self.apply()
        self.assertEqual(self.apply()["submitted"], 1)
        chunks, points = index.search_snapshot(self.home)
        self.assertEqual(set(chunks), {"0", "1"})
        self.assertEqual(set(points), {p.id for p in self.points})
        self.assertEqual(self.embed.call_count, 3)

    def test_conflicting_citation_and_lost_checkpoint_fail_closed(self):
        self.apply()
        self.points[0].payload["historical"] = True
        with self.assertRaises(index.VectorStoreError):
            index.run(home=self.home, verify=True)
        (self.home / "embeddings.json").unlink()
        with self.assertRaises(index.VectorStoreError):
            self.apply()
        self.assertEqual(self.embed.call_count, 2)
        self.store.insert_missing.assert_called_once()
