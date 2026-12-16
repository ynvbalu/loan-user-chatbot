"""All provider traffic is mocked. No local API credentials or output files are used."""

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from src.rag import embeddings
from src.rag.mistral_embeddings import (
    DIMENSIONS,
    ENDPOINT,
    MAX_BATCH_BYTES,
    MAX_BATCH_SIZE,
    MODEL,
    PINNED_MODEL,
    EmbeddingError,
    embed_batch,
)


def response(count, *, model=PINNED_MODEL):
    # Reverse the response order to test alignment by index rather than list position.
    return {
        "model": model,
        "data": [
            {"index": i, "embedding": [i + 0.5] * DIMENSIONS}
            for i in reversed(range(count))
        ],
        "usage": {"prompt_tokens": count * 5},
    }


class MistralClientTest(unittest.TestCase):
    def request(self, handler, inputs=None):
        with httpx.Client(transport=httpx.MockTransport(handler), trust_env=False) as client:
            return embed_batch(client, "offline-test", ["first", "second"] if inputs is None else inputs)

    def test_request_and_reordered_response(self):
        def handler(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(str(request.url), ENDPOINT)
            self.assertEqual(json.loads(request.content), {
                "input": ["first", "second"], "model": "mistral-embed-2312", "encoding_format": "float",
            })
            self.assertTrue(request.headers["Authorization"] == "Bearer offline-test")
            self.assertEqual(request.extensions["timeout"]["connect"], 10)
            return httpx.Response(200, json=response(2))

        batch = self.request(handler)
        self.assertEqual([v[0] for v in batch.vectors], [0.5, 1.5])
        self.assertEqual(batch.prompt_tokens, 10)

    def test_reject_unusable_vectors(self):
        for values in ([], [0] * 1024, [True] * 1024, ["1"] * 1024,
                       [float("nan")] * 1024, [float("inf")] * 1024):
            payload = response(2)
            payload["data"][0]["embedding"] = values
            with self.assertRaises(EmbeddingError):
                self.request(lambda _: httpx.Response(200, content=json.dumps(payload).encode()))

    def test_reject_incomplete_or_ambiguous_batch(self):
        for index in (-1, 0, 2, "1", True):
            payload = response(2)
            payload["data"][0]["index"] = index
            with self.assertRaises(EmbeddingError):
                self.request(lambda _: httpx.Response(200, json=payload))
        for payload in (response(1), response(2, model="other"), {}, {"data": None},
                        dict(response(2), usage={"prompt_tokens": -1})):
            with self.assertRaises(EmbeddingError):
                self.request(lambda _: httpx.Response(200, json=payload))

    def test_http_errors_and_timeouts_are_safe_and_never_replayed(self):
        for status in (301, 401, 429, 503, None):
            calls = []

            def handler(request):
                calls.append(True)
                if not status:
                    raise httpx.ReadTimeout("sensitive detail")
                return httpx.Response(status, text="sensitive detail",
                                      headers={"Location": "https://example.invalid"})

            with self.assertRaises(EmbeddingError) as failure:
                self.request(handler)
            self.assertNotIn("sensitive", str(failure.exception))
            self.assertEqual(len(calls), 1)

    def test_input_limits_never_truncate(self):
        for inputs in ([], [" "], ["é" * 1025], ["a"] * 17, ["a" * 2000] * 4):
            with self.assertRaises(EmbeddingError):
                self.request(lambda _: self.fail("Unexpected request"), inputs)


class EmbeddingRunTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.path = root / "chunks.json"
        self.output = root / "embeddings.json"
        self.pending = root / "embeddings.partial.json"
        self.requests = []
        self.enterContext(patch.dict(os.environ, {
            "LLM_PROVIDER": "openai", "EMBEDDING_PROVIDER": "mistral",
            "EMBEDDING_MODEL": MODEL, "MISTRAL_API_KEY": "offline-test",
        }))
        self.env = self.enterContext(patch.object(embeddings, "dotenv_values", return_value={}))
        self.enterContext(patch.object(embeddings.tiktoken, "get_encoding", return_value=None))
        self.enterContext(patch.object(embeddings, "ingest", return_value={}))
        self.groups = {"active": [], "archived": []}
        for i in range(20):
            status = "active" if i < 18 else "archived"
            self.groups[status].append({
                "chunk_id": str(i), "classification": "public-training", "status": status,
                "prefix": f"Heading {i}\n", "text": "x" * 600, "page": i + 1,
                "document_id": "TEST-001", "version": "1.0", "section": str(i + 1),
            })
        self.saved = {
            "chunking_version": 1, "budget": {"max_tokens": 160}, "as_of": "2026-12-13",
            "encoding": "test", "strategies": {"section_aware": self.groups},
        }
        self.enterContext(patch.object(embeddings, "build_chunks", return_value=self.saved))
        self.path.write_text(json.dumps(self.saved), encoding="utf-8")

    def execute(self, mode="live", responder=None):
        def handler(request):
            self.assertEqual(json.loads(request.content)["model"], PINNED_MODEL)
            inputs = json.loads(request.content)["input"]
            self.requests.append(inputs)
            if responder:
                return responder(len(inputs))
            return httpx.Response(200, json=response(len(inputs)))

        return embeddings.run(
            mode=mode, path=self.path, output=self.output, transport=httpx.MockTransport(handler),
        )

    def test_plan_needs_no_key_or_provider(self):
        report = self.execute("plan")
        self.env.assert_not_called()
        self.assertEqual((report["active"], report["archived"]), (18, 2))
        self.assertEqual(self.requests, [])
        self.assertFalse(self.output.exists())

    def test_probe_one_then_resume_and_reuse(self):
        first = self.execute("probe")
        self.assertEqual((first["generated"], first["requests"]), (1, 1))
        self.assertEqual(self.requests, [["Heading 0\n" + "x" * 600]])
        self.assertTrue(self.pending.exists())
        self.assertFalse(self.output.exists())
        self.assertEqual(self.execute("probe")["requests"], 0)
        result = self.execute()
        self.assertEqual((result["generated"], result["cached"]), (19, 1))
        self.assertEqual(result["reported_prompt_tokens"], 95)
        self.assertEqual(self.execute()["requests"], 0)
        self.assertFalse(self.pending.exists())
        self.assertEqual(len({s for batch in self.requests for s in batch}), 20)
        for batch in self.requests:
            self.assertLessEqual(len(batch), MAX_BATCH_SIZE)
            self.assertLessEqual(sum(len(s.encode()) for s in batch), MAX_BATCH_BYTES)
        output = json.loads(self.output.read_bytes())
        self.assertEqual(output["status"], "ready")
        self.assertEqual(output["prompt_tokens"], 100)
        self.assertEqual(len(output["active"]), 18)
        self.assertEqual(len(output["archived"]), 2)
        self.assertEqual(output["archived"][0]["page"], 19)
        self.assertEqual(output["active"][1]["embedding"][0], 0.5)
        self.assertNotIn(b"offline-test", self.output.read_bytes())

    def test_missing_key_or_wrong_provider_stops_before_request(self):
        for env in ({"MISTRAL_API_KEY": ""}, {"EMBEDDING_PROVIDER": "other"},
                    {"EMBEDDING_MODEL": "other"}):
            with patch.dict(os.environ, env), self.assertRaises(EmbeddingError):
                self.execute()
        self.assertEqual(self.requests, [])

    def test_stale_and_invalid_sources_never_sent(self):
        self.path.write_text("{}", encoding="utf-8")
        with self.assertRaises(EmbeddingError):
            self.execute()
        for change in ({"text": "z" * 3000}, {"classification": "private"}, {"chunk_id": "0"}):
            with patch.dict(self.groups["archived"][-1], change):
                self.path.write_text(json.dumps(self.saved), encoding="utf-8")
                with self.assertRaises(EmbeddingError):
                    self.execute()
        self.assertEqual(self.requests, [])

    def test_failed_batch_leaves_only_completed_work(self):
        def handler(n):
            if len(self.requests) == 2:
                return httpx.Response(429)
            return httpx.Response(200, json=response(n))

        with self.assertRaisesRegex(EmbeddingError, "429"):
            self.execute(responder=handler)
        self.assertFalse(self.output.exists())
        self.assertEqual(len(json.loads(self.pending.read_bytes())["active"]), 1)
        self.assertEqual(self.execute()["cached"], 1)
        self.assertEqual(self.requests[1], self.requests[2])

    def test_old_unversioned_checkpoint_never_resumes_with_pinned_inputs(self):
        self.execute("probe")
        data = json.loads(self.pending.read_bytes())
        data["returned_model"] = MODEL
        self.pending.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(EmbeddingError, "Unversioned partial"):
            self.execute()
        self.assertEqual(len(self.requests), 1)

    def test_invalid_checkpoint_or_model_change_stops_run(self):
        self.execute("probe")
        with self.assertRaisesRegex(EmbeddingError, "model changed"):
            self.execute(responder=lambda n: httpx.Response(200, json=response(n, model=MODEL)))
        data = json.loads(self.pending.read_bytes())
        data["active"][0]["chunk_id"] = "different"
        self.pending.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(EmbeddingError, "Invalid local"):
            self.execute()
        self.assertEqual(len(self.requests), 2)

    def test_missing_usage_stays_unknown(self):
        def handler(n):
            data = response(n)
            data.pop("usage")
            return httpx.Response(200, json=data)

        self.assertIsNone(self.execute(responder=handler)["reported_prompt_tokens"])
        self.assertIsNone(json.loads(self.output.read_bytes())["prompt_tokens"])


if __name__ == "__main__":
    unittest.main()
