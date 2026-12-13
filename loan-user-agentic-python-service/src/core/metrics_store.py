"""Local, append-only measurements. Never accept raw chat payloads or responses."""
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from threading import Lock
from uuid import UUID

from src.config.provider import Provider
from src.core.models import MetricsSummary, RequestMetrics, ToolName


_SCHEMA = """
CREATE TABLE IF NOT EXISTS request_metrics (
    id INTEGER PRIMARY KEY,
    recorded_at_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    session_hash TEXT,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    outcome TEXT NOT NULL,
    http_status INTEGER NOT NULL,
    tool_used TEXT,
    replayed INTEGER NOT NULL CHECK (replayed IN (0, 1)),
    model_calls INTEGER NOT NULL,
    reported_calls INTEGER NOT NULL,
    usage_status TEXT NOT NULL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    total_tokens INTEGER,
    cost_status TEXT NOT NULL,
    estimated_cost_usd REAL,
    latency_ms REAL NOT NULL,
    model_latency_ms REAL NOT NULL,
    tool_latency_ms REAL NOT NULL,
    tool_calls INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO request_metrics (
    session_hash, provider, model, prompt_version, outcome, http_status, tool_used, replayed,
    model_calls, reported_calls, usage_status, input_tokens, output_tokens, total_tokens,
    cost_status, estimated_cost_usd, latency_ms, model_latency_ms, tool_latency_ms, tool_calls
) VALUES (
    :session_hash, :provider, :model, :prompt_version, :outcome, :http_status, :tool_used, :replayed,
    :model_calls, :reported_calls, :usage_status, :input_tokens, :output_tokens, :total_tokens,
    :cost_status, :estimated_cost_usd, :latency_ms, :model_latency_ms, :tool_latency_ms, :tool_calls
)
"""


_SUMMARY = """
SELECT COUNT(*) AS total_requests,
       COALESCE(SUM(replayed), 0) AS replayed_requests,
       COUNT(*) FILTER (WHERE http_status >= 400) AS http_errors,
       COALESCE(SUM(model_calls), 0) AS model_calls,
       COALESCE(SUM(tool_calls), 0) AS tool_calls,
       COUNT(*) FILTER (WHERE usage_status IN ('partial', 'unavailable')) AS incomplete_usage_requests,
       COUNT(*) - COUNT(estimated_cost_usd) AS missing_cost_requests,
       CASE WHEN COUNT(*) FILTER (WHERE usage_status IN ('partial', 'unavailable')) = 0
            THEN COALESCE(SUM(total_tokens), 0) END AS total_tokens,
       CASE WHEN COUNT(*) = COUNT(estimated_cost_usd)
            THEN COALESCE(SUM(estimated_cost_usd), 0.0) END AS estimated_cost_usd,
       SUM(total_tokens) AS reported_tokens,
       SUM(estimated_cost_usd) AS known_cost_usd,
       AVG(latency_ms) AS average_latency_ms
FROM request_metrics
WHERE :provider IS NULL OR provider = :provider
"""


class MetricsStore:
    def __init__(self, path: Path):
        self.path = path
        self._writer = Lock()

    def record(self, metrics: RequestMetrics, *, provider: str, model: str, prompt_version: str,
               session_id: UUID | None, outcome: str, http_status: int,
               tool_used: ToolName | None, replayed: bool) -> None:
        values = {
            **metrics.model_dump(),
            "session_hash": sha256(session_id.bytes).hexdigest() if session_id else None,
            "provider": provider,
            "model": model,
            "prompt_version": prompt_version,
            "outcome": outcome,
            "http_status": http_status,
            "tool_used": tool_used,
            "replayed": replayed,
        }
        # Use one short-lived connection per worker. Never share a connection across threads.
        with self._writer:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=0.15)) as db, db:
                db.execute(_SCHEMA)
                db.execute(_INSERT, values)

    def summary(self, provider: Provider | None = None) -> MetricsSummary:
        """Read one snapshot without creating a database on a fresh install."""
        try:
            self.path.stat()
        except FileNotFoundError:
            return MetricsSummary()

        uri = self.path.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0.15)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(_SUMMARY, {"provider": provider}).fetchone()
            return MetricsSummary(**dict(row))
