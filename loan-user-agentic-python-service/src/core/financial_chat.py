"""Terminal, extractive search over reviewed public documents. No business tools."""

import logging
import re
from typing import get_args

from src.config.provider import Provider
from src.core import retrieval_details
from src.core.models import ChatResponse, FinancialCitation, FinancialData, FinancialSource
from src.core.token_usage import measure_tool
from src.rag import chat, financial_evidence, financial_search
from src.rag.financial import VA_LOCATIONS

logger = logging.getLogger(__name__)
TOOL = "search_financial_documents"
PROMPT_VERSION = f"{financial_evidence.VERSION}-steps-{financial_evidence.PROCEDURE_VERSION}"


def sources() -> tuple[FinancialSource, ...]:
    # The offline verifier also imports the formatter, without provider credentials.
    from src.config import settings

    if settings.FINANCIAL_CHAT_ENABLED and settings.LLM_PROVIDER == Provider.MISTRAL:
        return get_args(FinancialSource)
    return ()


def _citation(hit: dict, scope: FinancialSource) -> FinancialCitation:
    # Build links from the pinned catalog, never a model or vector-store URL.
    ref = hit["citation"]
    doc = financial_search.SOURCES[ref["source_id"]]
    if (ref["authority"] != scope or ref["edition"] != doc.edition
            or doc.historical != (scope == "historical_manual")):
        raise ValueError("Unexpected financial source")
    page = ref["page"] if doc.historical else None
    url = f"{doc.edition_url}#page={page}" if doc.historical else f'{doc.url}#{ref["anchor"]}'
    return FinancialCitation(document_id=doc.identifier, title=doc.title, edition=doc.edition,
                             anchor=ref["anchor"], page=page, url=url, quote=hit["text"])


def valid_review_passages(hits: object, scope: FinancialSource) -> bool:
    """Check every passage before sending the shortlist to the evidence model."""
    if not isinstance(hits, list) or len(hits) > 5:
        return False
    try:
        for hit in hits:
            citation = _citation(hit, scope)
            ref = hit["citation"]
            if not citation.quote.strip() or ref["historical"] is not (scope == "historical_manual"):
                return False
            if scope == "historical_manual":
                if type(ref["page"]) is not int or (citation.page, citation.anchor) not in VA_LOCATIONS:
                    return False
            else:
                commentary = "-Interp-" in citation.anchor
                section = citation.document_id.split(".")[-1]
                if (ref.get("page") is not None or "." in citation.anchor
                        or commentary != (scope == "official_interpretation")
                        or (commentary and not citation.anchor.startswith(section + "-"))):
                    return False
    except (ValueError, TypeError, KeyError):
        return False
    return True


def _location(hit: dict) -> tuple:
    ref = hit["citation"]
    # Compare numbered paragraphs numerically and preserve parent-before-child order.
    anchor = tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", ref["anchor"]))
    return ref["source_id"], ref.get("page", 0), anchor, ref.get("start", 0)


def retrieve(question: str, scope: FinancialSource) -> dict:
    with measure_tool():
        return financial_search.run(question, issuer="VA" if scope == "historical_manual" else "CFPB",
                                    authority=scope, live=True)


def assess(question: str, hits: list, model, budget):
    decision, chosen = financial_evidence.classify(question, hits, model, budget)
    if (trace := retrieval_details.current.get()) and trace.ranking:
        trace.cited.update(hits[i]["citation"]["chunk_id"] for i in chosen)
    return decision, chosen


def _extract(question: str, scope: FinancialSource) -> ChatResponse:
    model, budget = chat.client()
    report = retrieve(question, scope)
    hits = report["candidates"]
    decision, chosen = assess(question, hits, model, budget)
    return format_selection(scope, hits, decision, chosen, report.get("prompt_tokens"))


def format_selection(scope, hits, decision, chosen, embedding_tokens) -> ChatResponse:
    """Render the same verified extracts for service requests and offline scoring."""
    historical = scope == "historical_manual"
    if decision in ("abstain", "empty_scope"):
        return ChatResponse(tool_used=TOOL, status="MESSAGE", message=(
            "The selected documents do not support every part of this question. "
            "Try a narrower question or choose another source."
        ))
    if decision != "supported" or not chosen:
        raise ValueError("Unverified selection")
    ordered = sorted((hits[i] for i in chosen), key=_location)
    data = FinancialData(source=scope, historical=historical, retrieved=len(hits),
                         embedding_tokens=embedding_tokens,
                         citations=[_citation(hit, scope) for hit in ordered])
    label = {"regulation": "CFPB Regulation X", "official_interpretation": "CFPB official interpretations",
             "historical_manual": "Archived VA manual · Historical reference only"}[scope]
    lines = [label + " · " + data.citations[0].edition + " edition"]
    for i, ref in enumerate(data.citations, 1):
        location = f"§ {ref.anchor}, page {ref.page}" if ref.page else ref.anchor
        lines.append(f"[{i}] {ref.title} · {location}\n{ref.quote}\n{ref.url}")
    return ChatResponse(message="\n\n".join(lines), status="SUCCESS", tool_used=TOOL, data=data)


def search(question: str, scope: FinancialSource) -> ChatResponse:
    try:
        return _extract(question, scope)
    except TimeoutError:
        raise
    except Exception as exc:
        # Never fall back to the agent or expose provider payloads and local paths.
        logger.warning("Financial search unavailable (%s)", type(exc).__name__)
        return ChatResponse(status="ERROR", tool_used=TOOL, message=(
            "Financial search could not verify the evidence. Check the financial index and "
            "provider configuration or try a shorter question."
        ))
