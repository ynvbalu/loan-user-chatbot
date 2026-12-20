"""Collect only the current request's verified ranking, outside the model conversation."""
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic

from src.core.models import ChatResponse, FinancialData, PolicyData, RankedPassage, RetrievalDetails
from src.rag.strategy import SearchStrategy


@dataclass
class RetrievalTrace:
    started: float
    ranking: dict | None = None
    hits: list[dict] = field(default_factory=list)
    sent: set[str] = field(default_factory=set)
    cited: set[str] = field(default_factory=set)

    def record(self, *, scope, strategy, revision, as_of, model, candidates, hits, since, previous=None):
        self.ranking = dict(scope=scope, strategy=strategy, revision=revision, as_of=as_of,
                            embedding_model=model, vector_store="Qdrant" if model else None,
                            candidates=candidates, retrieval_ms=round((monotonic() - since) * 1000, 2))
        self.hits = []
        self.sent.clear()
        self.cited.clear()
        for rank, hit in enumerate(hits[:5], 1):
            ref = hit if scope == "policy" else hit["citation"]
            key = ref["chunk_id"]
            text = " ".join(hit["text"].split())
            self.hits.append(dict(key=key, rank=rank, previous_rank=previous[key] if previous else None,
                                  document_id=ref["document_id"] if scope == "policy" else ref["source_id"],
                                  version=ref["version"] if scope == "policy" else ref["edition"],
                                  section=ref["section"] if scope == "policy" else ref["anchor"],
                                  page=ref.get("page"), excerpt=text if len(text) <= 220 else text[:219] + "…"))

    def finish(self, outcome: ChatResponse | None) -> RetrievalDetails | None:
        if not self.ranking or not outcome or outcome.status not in ("SUCCESS", "NEEDS_INPUT", "MESSAGE"):
            return None
        policy = self.ranking["scope"] == "policy"
        expected = "search_loan_policies" if policy else "search_financial_documents"
        if outcome.tool_used != expected:
            return None
        if isinstance(outcome.data, PolicyData):
            self.cited = {c.chunk_id for c in outcome.data.citations}
        if isinstance(outcome.data, FinancialData) and outcome.data.source != self.ranking["scope"]:
            return None
        if outcome.status != "SUCCESS":
            self.cited.clear()
        passages = [RankedPassage(**{k: v for k, v in hit.items() if k != "key"},
                                  sent=hit["key"] in self.sent, cited=hit["key"] in self.cited)
                    for hit in self.hits]
        return RetrievalDetails(**self.ranking, passages=passages,
                                total_ms=round((monotonic() - self.started) * 1000, 2))


# Contexts copied to the LangChain worker and asyncio.to_thread share one
# per-turn instance. Only the bounded, validated response enters the replay cache.
current: ContextVar[RetrievalTrace | None] = ContextVar("retrieval_details", default=None)


def policy_ranking(scope, strategy, hits, since, previous=None):
    if trace := current.get():
        trace.record(scope="policy", strategy=strategy, revision=scope.revision or scope.manifest_revision,
                     as_of=scope.when, model=None if strategy == SearchStrategy.KEYWORD else scope.model,
                     candidates=len(hits), hits=hits, previous=previous, since=since)
