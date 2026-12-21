"""Opt-in, local review foundation shared by FastAPI and the demonstration."""

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .graph import ReviewGraph


def create_review_graph() -> "ReviewGraph | None":
    if os.getenv("REVIEW_GRAPH_ENABLED", "").strip().casefold() != "true":
        return None

    from .graph import ReviewGraph

    return ReviewGraph()
