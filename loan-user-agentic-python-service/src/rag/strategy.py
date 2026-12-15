"""Policy search choices shared by the API and the offline retrieval code."""

from enum import StrEnum


class SearchStrategy(StrEnum):
    SEMANTIC = "semantic"
    KEYWORD = "keyword"
    HYBRID = "hybrid"
    HYBRID_RERANKED = "hybrid_reranked"


def enabled_strategies(value: str) -> frozenset[SearchStrategy]:
    """Keep the original semantic path available for clients that omit the field."""
    try:
        configured = {SearchStrategy(item.strip()) for item in value.split(",")}
    except ValueError:
        raise ValueError("RAG_SEARCH_STRATEGIES contains an invalid policy search strategy") from None
    return frozenset(configured | {SearchStrategy.SEMANTIC})


class StrategyUnavailable(RuntimeError):
    """A requested local search component could not run."""
