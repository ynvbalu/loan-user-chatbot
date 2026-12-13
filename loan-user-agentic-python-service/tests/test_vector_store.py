"""Provider-neutral and Qdrant Cloud checks using only synthetic responses."""

import json
import os
import unittest
from unittest.mock import patch

import httpx

from src.rag.qdrant import POLICIES, run
from src.rag.vector_store import CollectionInfo, VectorStoreError, check_collection


def details(*, status="green", vectors=None, metadata=None, count=0):
    return httpx.Response(200, json={
        "status": "ok",
        "result": {
            "status": status, "points_count": count,
            "config": {
                "params": {"vectors": vectors if vectors is not None else {
                    "size": 1024, "distance": "Cosine",
                }},
                "metadata": POLICIES.metadata if metadata is None else metadata,
            },
        },
    })


class StoreContractTest(unittest.TestCase):
    def test_alternative_adapter_uses_same_checks(self):
        class TestStore:
            spec = POLICIES
            info = None

            def inspect(self):
                return self.info

            def create(self):
                self.info = CollectionInfo(1024, "cosine", POLICIES.metadata, True, 0)

        store = TestStore()
        with self.assertRaises(VectorStoreError):
            check_collection(store)
        created = check_collection(store, create=True)
        self.assertEqual(created, check_collection(store))


class QdrantTest(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.settings = {
            "QDRANT_URL": "https://example.region.cloud.qdrant.io:6333/",
            "QDRANT_API_KEY": "synthetic-key",
        }
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch("src.rag.qdrant.dotenv_values", return_value=self.settings))

    def execute(self, *responses, create=False):
        queue = iter(responses)

        def handler(request):
            self.requests.append(request.method)
            self.assertEqual(request.url.path, "/collections/loan_policies")
            self.assertEqual(request.url.host, "example.region.cloud.qdrant.io")
            self.assertTrue(request.headers["api-key"] == "synthetic-key")
            self.assertEqual(request.extensions["timeout"]["connect"], 5.0)
            if request.method == "PUT":
                self.assertEqual(json.loads(request.content), {
                    "vectors": {"size": 1024, "distance": "Cosine"},
                    "metadata": {
                        "embedding_provider": "mistral", "embedding_model": "mistral-embed",
                        "schema_version": "1", "chunking_version": "1", "strategy": "section_aware",
                    },
                })
            response = next(queue)
            if isinstance(response, Exception):
                raise response
            return response

        return run(create=create, transport=httpx.MockTransport(handler))

    def test_missing_collection_is_read_only_by_default(self):
        with self.assertRaisesRegex(VectorStoreError, "not found"):
            self.execute(httpx.Response(404))
        self.assertEqual(self.requests, ["GET"])

    def test_provision_then_check_is_idempotent(self):
        result = self.execute(httpx.Response(404), httpx.Response(200, json={"result": True}),
                              details(), create=True)
        self.assertEqual(result, self.execute(details(), create=True))
        self.assertEqual(self.requests, ["GET", "PUT", "GET", "GET"])
        self.assertEqual(result["points"], 0)
        self.assertTrue(result["healthy"])

    def test_existing_data_left_untouched(self):
        info = self.execute(details(count=37), create=True)
        self.assertEqual(info["points"], 37)
        self.assertEqual(self.requests, ["GET"])
        self.assertNotIn("synthetic-key", str(info))
        self.assertNotIn("qdrant.io", str(info))

    def test_wrong_vector_configuration_never_overwritten(self):
        for vectors in (
            {"size": 384, "distance": "Cosine"}, {"size": 1024, "distance": "Dot"},
            {"other": {"size": 1024, "distance": "Cosine"}},
            {"size": 1024, "distance": "Cosine", "datatype": "uint8"},
            {"size": 1024, "distance": "Cosine", "multivector_config": {"comparator": "max_sim"}},
        ):
            with self.subTest(vectors=vectors), self.assertRaises(VectorStoreError):
                self.execute(details(vectors=vectors), create=True)
        self.assertNotIn("PUT", self.requests)

    def test_mismatched_embedding_or_strategy_is_rejected(self):
        for metadata in ({}, dict(POLICIES.metadata, embedding_model="other"),
                         dict(POLICIES.metadata, strategy="fixed"),
                         dict(POLICIES.metadata, chunking_version="0")):
            with self.assertRaisesRegex(VectorStoreError, "metadata"):
                self.execute(details(metadata=metadata), create=True)
        self.assertNotIn("PUT", self.requests)

    def test_concurrent_create_requires_matching_schema(self):
        with self.assertRaisesRegex(VectorStoreError, "metadata"):
            self.execute(httpx.Response(404), httpx.Response(409), details(metadata={}), create=True)
        self.assertEqual(self.requests, ["GET", "PUT", "GET"])

    def test_failure_after_create_is_not_reported_as_success(self):
        with self.assertRaisesRegex(VectorStoreError, "not found"):
            self.execute(httpx.Response(404), httpx.Response(200), httpx.Response(404), create=True)
        self.assertEqual(self.requests, ["GET", "PUT", "GET"])

    def test_unconfirmed_create_never_replays_write(self):
        with self.assertRaisesRegex(VectorStoreError, "timed out"):
            self.execute(httpx.Response(404), httpx.ReadTimeout("sensitive"), create=True)
        self.assertEqual(self.requests, ["GET", "PUT"])

    def test_reject_unhealthy_or_malformed_responses(self):
        for response in (details(status="red"), details(count=-1), httpx.Response(200, json={}),
                         httpx.Response(200, text="private response"), httpx.Response(200, json=[])):
            with self.assertRaises(VectorStoreError):
                self.execute(response, create=True)
        self.assertNotIn("PUT", self.requests)

    def test_failures_do_not_leak_details_or_follow_redirects(self):
        for response in (
            httpx.ConnectError("private response"), httpx.ReadTimeout("private response"),
            httpx.Response(302, headers={"Location": "https://other.invalid"}),
            *(httpx.Response(code, text="private response") for code in (401, 403, 429, 503)),
        ):
            with self.assertRaises(VectorStoreError) as failure:
                self.execute(response, create=True)
            self.assertNotIn("private", str(failure.exception))
            self.assertNotIn("synthetic-key", str(failure.exception))
        self.assertEqual(self.requests, ["GET"] * 7)

    def test_bad_credentials_or_destination_block_requests(self):
        for url in ("", "http://example.cloud.qdrant.io", "https://example.cloud.qdrant.io.invalid",
                    "https://user@example.cloud.qdrant.io", "https://example.cloud.qdrant.io/path",
                    "https://example.cloud.qdrant.io:1234", "https://example.cloud.qdrant.io?key=x"):
            with patch.dict(os.environ, QDRANT_URL=url), self.assertRaises(VectorStoreError):
                self.execute(create=True)
        for key in ("", "invalid\nkey"):
            with patch.dict(os.environ, QDRANT_API_KEY=key), self.assertRaises(VectorStoreError):
                self.execute(create=True)
        self.assertFalse(self.requests)


if __name__ == "__main__":
    unittest.main()
