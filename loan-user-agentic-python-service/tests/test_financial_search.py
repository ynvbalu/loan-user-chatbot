"""Read-only financial searches against synthetic passages and HTTP transports."""

import json
import os
import unittest
from time import monotonic
from unittest.mock import Mock, patch

import httpx

from src.core.turn_deadline import Deadline, deadline
from src.rag import financial_search as search
from src.rag.financial_index import FINANCIAL
from src.rag.vector_store import VectorPoint, VectorStoreError


class FinancialSearchTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "MISTRAL_API_KEY": "offline", "QDRANT_API_KEY": "offline",
            "QDRANT_URL": "https://example.region.cloud.qdrant.io",
        }))
        self.calls = []
        self.vector = [1.0] + [0.0] * 1023
        self.chunks, self.points = {}, {}
        for i, source in enumerate(["VA-26-3", "CFPB-1024.31"] + ["CFPB-1024.40"] * 7):
            ref = search.SOURCES[source]
            authority = "historical_manual" if not i else "official_interpretation" if i == 2 else "regulation"
            payload = dict(chunk_id=str(i), source_id=source, edition=ref.edition,
                           classification="financial-reference", anchor=f"a-{i}", parent_anchors=["a"],
                           authority=authority, historical=ref.historical, url=ref.url + f"#a-{i}")
            if not i:
                payload["page"] = 18
            self.chunks[str(i)] = dict(payload, text=f"local excerpt {i}", heading="Synthetic")
            self.points[f"id-{i}"] = VectorPoint(f"id-{i}", self.vector, payload)
        self.enterContext(patch.object(search, "search_snapshot", return_value=(self.chunks, self.points)))
        self.count = len(self.points)
        self.change = lambda rows: None

    def handle(self, request):
        self.calls.append(request.method)
        if request.url.host == "api.mistral.ai":
            self.assertEqual(request.method, "POST")
            body = json.loads(request.content)
            self.assertEqual(body["input"], ["synthetic question"])
            self.assertEqual(body["model"], "mistral-embed-2312")
            return httpx.Response(200, json={"model": body["model"],
                                            "data": [{"index": 0, "embedding": self.vector}]})
        path = "/collections/loan_financial_references"
        if request.method == "GET":
            self.assertEqual(request.url.path, path)
            config = {"metadata": FINANCIAL.metadata,
                      "params": {"vectors": {"size": 1024, "distance": "Cosine"}}}
            result = {"config": config, "status": "green", "points_count": self.count}
        else:
            self.assertEqual((request.method, request.url.path), ("POST", path + "/points/query"))
            body = json.loads(request.content)
            self.allowed = body["filter"]["must"][0]["has_id"]
            self.assertEqual(body["limit"], 64)
            rows = [dict(id=k, payload=dict(self.points[k].payload), score=1.0) for k in self.allowed[:64]]
            self.change(rows)
            result = {"points": rows}
        return httpx.Response(200, json={"status": "ok", "result": result})

    def query(self, issuer="CFPB", live=True, **kwargs):
        transport = httpx.MockTransport(self.handle)
        return search.run("synthetic question", issuer=issuer, live=live,
                          mistral_transport=transport, qdrant_transport=transport, **kwargs)

    def test_chat_details_use_verified_hits_and_actual_model_selection(self):
        from langchain_core.messages import AIMessage
        from src.core import financial_chat, retrieval_details
        from src.rag import chat
        trace = retrieval_details.RetrievalTrace(monotonic())
        token = retrieval_details.current.set(trace)
        self.addCleanup(retrieval_details.current.reset, token)
        real_run = search.run
        transport = httpx.MockTransport(self.handle)
        model = Mock()
        model.invoke.return_value = AIMessage(content='{"parts":[["E2"]]}')
        with patch.object(search, "run", side_effect=lambda *a, **kw: real_run(
                *a, **kw, mistral_transport=transport, qdrant_transport=transport)), \
                patch.object(chat, "client", return_value=(model, Mock())):
            response = financial_chat.search("synthetic question", "regulation")
        details = trace.finish(response)
        self.assertEqual(details.scope, "regulation")
        self.assertEqual(details.candidates, 7)
        self.assertEqual(len(details.passages), 5)
        self.assertTrue(all(p.sent for p in details.passages))
        self.assertEqual([p.rank for p in details.passages if p.cited], [2])
        self.assertEqual(details.passages[1].excerpt, response.data.citations[0].quote)
        self.assertEqual(self.calls, ["GET", "POST", "POST"])

    def test_preview_empty_and_unknown_scopes_do_not_connect(self):
        self.assertEqual(self.query(live=False)["eligible"], 8)
        for filters in [dict(edition="2025-01-01"), dict(source_id="VA-26-3"),
                        dict(authority="historical_manual")]:
            self.assertEqual(self.query(**filters)["status"], "empty_scope")
        for filters in [dict(issuer="training"), dict(source_id="TEST-001"),
                        dict(edition="current"), dict(authority="internal")]:
            with self.assertRaises(search.IngestionError):
                self.query(**filters)
        self.assertFalse(self.calls)

    def test_filter_before_ranking_and_render_from_local_text(self):
        hits = self.query(source_id="CFPB-1024.40", edition="2023-04-19", authority="regulation")["candidates"]
        self.assertEqual(self.allowed, [f"id-{i}" for i in range(3, 9)])
        self.assertEqual(len(hits), 5)
        self.assertEqual(hits[0]["text"], "local excerpt 3")
        self.assertEqual(hits[0]["citation"]["anchor"], "a-3")
        self.assertEqual(self.calls, ["GET", "POST", "POST"])

    def test_commentary_and_historical_page_labels(self):
        comment = self.query(authority="official_interpretation")["candidates"][0]["citation"]
        self.assertEqual(self.allowed, ["id-2"])
        self.assertEqual(comment["authority"], "official_interpretation")
        manual = self.query("VA")["candidates"][0]["citation"]
        self.assertEqual(self.allowed, ["id-0"])
        self.assertTrue(manual["historical"])
        self.assertEqual((manual["page"], manual["edition"]), (18, "2017-06-09"))

    def test_invalid_results_abort_without_returning_partial_evidence(self):
        for change in [lambda rows: rows.pop(), lambda rows: rows[0].update(id="id-0"),
                       lambda rows: rows[1].update(rows[0]), lambda rows: rows[0].update(score=0.3),
                       lambda rows: rows[0]["payload"].update(url="changed")]:
            self.change = change
            with self.assertRaises(VectorStoreError):
                self.query()

    def test_incomplete_index_blocks_embedding(self):
        self.count -= 1
        with self.assertRaises(VectorStoreError):
            self.query()
        self.assertEqual(self.calls, ["GET"])

    def test_expired_after_inspection_prevents_spending(self):
        turn = Deadline(monotonic() + 60)
        token = deadline.set(turn)
        try:
            with patch.object(search, "embedding_key", side_effect=lambda: setattr(turn, "closed", True)):
                with self.assertRaises(TimeoutError):
                    self.query()
        finally:
            deadline.reset(token)
        self.assertEqual(self.calls, ["GET"])
