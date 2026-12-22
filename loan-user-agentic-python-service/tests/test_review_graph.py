"""Run the actual graph with local scenarios. No provider, index or business tools."""

import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableLambda
from langsmith import tracing_context

from src.review import create_review_graph


class ReviewGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, REVIEW_GRAPH_ENABLED="true"):
            cls.graph = create_review_graph()

    def test_complete_and_missing_files_take_different_exits(self):
        complete = self.graph.run("complete")
        self.assertEqual([s.node for s in complete], ["intake", "policy", "draft"])
        missing = self.graph.run("missing")
        self.assertEqual([s.node for s in missing], ["intake", "needs_evidence"])
        self.assertIn("cash-flow summary", missing[-1].detail)
        self.assertEqual(self.graph.run("complete"), complete)

    def test_policy_has_one_retry_and_never_drafts_on_failure(self):
        for scenario, end in (("retry", "draft"), ("outage", "manual_review")):
            with self.subTest(scenario=scenario):
                steps = self.graph.run(scenario)
                self.assertEqual([s.node for s in steps], ["intake", "policy", "policy", end])
                self.assertIn("timed out", steps[1].detail)
                self.assertIn("2", steps[2].detail)

    def test_step_limit_stops_before_an_unverified_draft(self):
        for limit, scenario in ((2, "retry"), (3, "complete")):
            with self.subTest(limit=limit), patch("src.review.graph.RECURSION_LIMIT", limit):
                steps = self.graph.run(scenario)
                self.assertEqual([s.node for s in steps], ["intake", "policy", "manual_review"])
                self.assertIn("limit", steps[-1].detail)

    def test_only_known_scenarios_are_accepted(self):
        for invalid in ("yes", "transfer all loans", "complete ", {"attempts": -1}, None):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                self.graph.run(invalid)

    def test_shared_app_graph_keeps_concurrent_runs_independent(self):
        names = ["complete", "missing", "retry", "outage"] * 4
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(self.graph.run, names))
        self.assertEqual([steps[-1].node for steps in results],
                         ["draft", "needs_evidence", "draft", "manual_review"] * 4)

    def test_parent_callbacks_cannot_observe_review_steps(self):
        events = []

        class Observer(BaseCallbackHandler):
            def on_chain_start(self, serialized, inputs, **kwargs):
                events.append(kwargs["name"])

            def on_chain_end(self, outputs, **kwargs):
                events.append("end")

        def parent(scenario):
            # The caller only returns a status, never the intermediate evidence.
            return self.graph.run(scenario)[-1].node

        with tracing_context(enabled=False):
            result = RunnableLambda(parent, name="caller").invoke("retry", {"callbacks": [Observer()]})
        self.assertEqual(result, "draft")
        self.assertEqual(events, ["caller", "end"])

    def test_cli_help_works_without_enabling_or_importing_langgraph(self):
        output = run_python("""
import sys
sys.modules["langgraph"] = None
sys.argv = ["src.review", "--help"]
from src.review.__main__ import main
main()
""")
        self.assertIn("python -m src.review", output)
        self.assertIn("outage", output)
        self.assertIn("REVIEW_GRAPH_ENABLED", output)

    def test_disabled_cli_and_bad_choices_report_failure(self):
        from src.review.__main__ import main

        for flag, scenario, reason in (("false", "missing", "REVIEW_GRAPH_ENABLED"),
                                       ("false", "typo", "invalid choice"),
                                       ("true", "typo", "invalid choice")):
            with (self.subTest(flag=flag, scenario=scenario),
                  patch.dict(os.environ, REVIEW_GRAPH_ENABLED=flag),
                  patch.object(sys, "argv", ["src.review", scenario]),
                  patch.object(sys, "stdout", StringIO()) as stdout,
                  patch.object(sys, "stderr", StringIO()) as stderr):
                with self.assertRaises(SystemExit) as stopped:
                    main()
                self.assertEqual(stopped.exception.code, 2)
                self.assertIn(reason, stderr.getvalue())
                self.assertEqual(stdout.getvalue(), "")

    def test_disabled_startup_without_langgraph(self):
        run_python("""
import sys
sys.modules["langgraph"] = None
from src.main import app
assert app.state.review_graph is None
assert "src.review.graph" not in sys.modules
""", MISTRAL_API_KEY="offline", LLM_PROVIDER="mistral")
        for flag in ("", "1", "false", "on", "typo"):
            with self.subTest(flag=flag), patch.dict(os.environ, REVIEW_GRAPH_ENABLED=flag):
                self.assertIsNone(create_review_graph())

    def test_enabled_cli_works_without_credentials_or_connections(self):
        output = run_python("""
import runpy, sys
attempts = []
def guard(event, args):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        attempts.append(event)
        raise AssertionError("Unexpected network access")
sys.addaudithook(guard)
sys.argv = ["src.review"]
runpy.run_module("src.review", run_name="__main__")
assert not attempts
assert not any(x in sys.modules for x in (
    "src.core.tools", "src.core.agent", "src.core.backend_client", "src.config.settings",
    "src.rag.retriever", "src.core.memory", "langchain_openai",
))
""", REVIEW_GRAPH_ENABLED="true", LANGSMITH_TRACING="true")
        for name in ("complete", "missing", "retry", "outage"):
            self.assertEqual(output.count(f"Scripted business file / {name}"), 1)

    def test_enabled_app_keeps_the_same_http_contract(self):
        with patch.dict(os.environ, OPENAI_API_KEY="offline", MISTRAL_API_KEY="offline"):
            from src.main import create_app
        with patch.dict(os.environ, REVIEW_GRAPH_ENABLED="false"):
            baseline = create_app(metrics_path=None)
        with patch.dict(os.environ, REVIEW_GRAPH_ENABLED="true"):
            enabled = create_app(metrics_path=None)
        self.assertEqual(enabled.openapi(), baseline.openapi())
        with TestClient(enabled) as client:
            self.assertEqual(client.get("/health").json()["status"], "healthy")
            self.assertEqual(enabled.state.review_graph.run("missing")[-1].node, "needs_evidence")
            self.assertEqual(client.post("/api/v1/review", json={}).status_code, 404)


def run_python(source, **env):
    # Fresh process avoids the application's cached imports and local .env.
    base = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "TIKTOKEN_CACHE_DIR", "TMPDIR")
            if key in os.environ}
    result = subprocess.run(
        [sys.executable, "-B", "-c", source], cwd=Path(__file__).resolve().parents[1],
        env={**base, "PYTHON_DOTENV_DISABLED": "1", **env}, check=True,
        timeout=30, stdout=subprocess.PIPE, text=True,
    )
    return result.stdout
