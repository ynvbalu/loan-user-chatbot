"""Aggregate reporting for the local chat service."""
import sqlite3

from fastapi import APIRouter, HTTPException, Request, Response

from src.config.provider import Provider
from src.core.models import MetricsSummary

router = APIRouter()


@router.get("/metrics/summary", response_model=MetricsSummary)
def metrics_summary(request: Request, response: Response, provider: Provider | None = None) -> MetricsSummary:
    """Summarize all recorded requests, optionally filtered by provider, including replays."""
    response.headers["Cache-Control"] = "no-store"
    store = request.app.state.metrics
    if store is not None:
        try:
            return store.summary(provider)
        except (sqlite3.Error, OSError, ValueError):
            pass
    raise HTTPException(status_code=503, detail="Metrics are unavailable.")
