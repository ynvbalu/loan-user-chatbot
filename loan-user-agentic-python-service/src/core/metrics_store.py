"""Local, append-only measurements. Never accept raw chat payloads or responses."""
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from threading import Lock
from uuid import UUID

from src.core.models import RequestMetrics, ToolName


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
