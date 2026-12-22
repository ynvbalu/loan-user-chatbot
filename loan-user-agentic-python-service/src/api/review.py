"""Explicit review actions. No route has access to loan tools."""

import asyncio
from dataclasses import dataclass, replace
from hashlib import sha256
from time import monotonic
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictBool

from src.config import settings
from src.config.settings import TURN_TIMEOUT_SECONDS
from src.core import financial_chat, retrieval_details
from src.core.memory import Reply, conversation
from src.core.models import FinancialSource, StructuredChatResponse
from src.core.turn_deadline import Deadline, deadline, remaining
from src.rag.mistral_embeddings import MAX_INPUT_BYTES
from src.review.fixtures import SCENARIOS
from src.review.models import ReviewResult, ReviewStart
from src.review.supervisor import Decision, ValidationSummary

router = APIRouter(prefix="/review", tags=["review"])


class EvidenceStart(BaseModel, extra="forbid"):
    session_id: UUID
    request_id: UUID
    financial_source: FinancialSource
    text: str = Field(min_length=1, max_length=4000)
    replay_only: StrictBool = False


class EvidenceResponse(StructuredChatResponse):
    request_id: UUID
    financial_source: FinancialSource
    steps: tuple[str, ...]
    supervisor: tuple[Decision, ...]
    validation: ValidationSummary
    transfer_cancelled: bool
    replayed: bool


@dataclass(frozen=True, kw_only=True)
class EvidenceReply(Reply):
    supervisor: tuple[Decision, ...]
    validation: ValidationSummary
    transfer_cancelled: bool = False


@router.get("/sources")
async def public_sources(request: Request, response: Response) -> tuple[FinancialSource, ...]:
    response.headers["Cache-Control"] = "no-store"
    return financial_chat.sources() if request.app.state.evidence_graph is not None else ()


async def review_evidence(body: EvidenceStart, request: Request) -> EvidenceReply:
    graph = request.app.state.evidence_graph
    source, text, key = body.financial_source, body.text.strip(), body.request_id
    if graph is None or source not in financial_chat.sources():
        raise HTTPException(404, "Public document review is disabled.")
    if not text or len(text.encode()) > MAX_INPUT_BYTES:
        raise HTTPException(422, "Enter a shorter public question.")
    try:
        chat = conversation(body.session_id)
    except RuntimeError as exc:
        raise HTTPException(503, "Chat is busy. Please try again.") from exc

    fingerprint = sha256(f"{source}\0{text}".encode()).digest()
    identity = "public:" + fingerprint.hex()
    started = monotonic()
    limit = Deadline(started + TURN_TIMEOUT_SECONDS)
    token = deadline.set(limit)
    trace = retrieval_details.RetrievalTrace(started) if settings.RAG_RETRIEVAL_DETAILS_ENABLED else None
    trace_token = retrieval_details.current.set(trace)
    try:
        async with asyncio.timeout(TURN_TIMEOUT_SECONDS), chat.serialized():
            remaining()
            previous = chat.review_receipt(key)
            if chat.replay(key) or (previous and previous.scenario != identity):
                raise HTTPException(409, "Request ID already used for another submission.")
            if previous:
                if not isinstance(previous.result, EvidenceReply):
                    raise HTTPException(503, "Previous review stopped. Start a new review.")
                return replace(previous.result, replayed=True)
            if body.replay_only:
                # The original may already have been billed before restart or eviction.
                raise HTTPException(410, "No retained result. Start a new review to search again.")
            # Keep the reservation on timeout. A paid worker can outlive its caller.
            receipt = chat.reserve_review(key, identity)
            pending, _, _ = chat.take_turn()
            try:
                result, case = await asyncio.to_thread(graph.run, text, source,
                                                       session_id=body.session_id, request_id=key)
                if case.session_id != body.session_id or case.request_id != key:
                    raise ValueError("Mismatched review")
                decisions = case.decisions
                remaining()
            except TimeoutError:
                raise
            except Exception as exc:
                raise HTTPException(503, "Could not verify public evidence.") from exc
            details = None
            if trace and case.checks and all(check.output_valid for check in case.checks):
                try:
                    details = trace.finish(result)
                except ValueError:
                    pass  # Optional ranking diagnostics must not trigger a second paid lookup.
            receipt.result = EvidenceReply(fingerprint, result.message, result, retrieval=details,
                                           supervisor=decisions, validation=case.summary(),
                                           transfer_cancelled=pending is not None)
            return receipt.result
    except TimeoutError as exc:
        raise HTTPException(504, "Review timed out. No automatic retry.") from exc
    finally:
        limit.closed = True
        deadline.reset(token)
        retrieval_details.current.reset(trace_token)


@router.get("/scenarios")
async def scenarios(request: Request, response: Response) -> list[str]:
    response.headers["Cache-Control"] = "no-store"
    return list(SCENARIOS) if request.app.state.review_graph is not None else []


@router.post("/start")
async def start_review(body: ReviewStart, request: Request, response: Response) -> ReviewResult:
    graph = request.app.state.review_graph
    if graph is None:
        raise HTTPException(404, "File review is disabled.")
    response.headers["Cache-Control"] = "no-store"
    try:
        chat = conversation(body.session_id)
    except RuntimeError as exc:
        raise HTTPException(503, "Chat is busy. Please try again.") from exc

    key = body.request_id
    limit = Deadline(monotonic() + TURN_TIMEOUT_SECONDS)
    token = deadline.set(limit)
    try:
        async with asyncio.timeout(TURN_TIMEOUT_SECONDS), chat.serialized():
            remaining()
            previous = chat.review_receipt(key)
            if chat.replay(key) or (previous and previous.scenario != body.scenario):
                raise HTTPException(409, "Request ID already used for another submission.")
            if previous:
                if previous.result is None:
                    raise HTTPException(503, "Previous review stopped. Start a new review.")
                return previous.result

            # Reserve the ID even on cancellation. A late retry cannot consume
            # a newer transfer proposal or start another worker for this ID.
            receipt = chat.reserve_review(key, body.scenario)
            pending, _, _ = chat.take_turn()
            try:
                steps = await asyncio.to_thread(graph.run, body)
                remaining()
                receipt.result = ReviewResult(request_id=key, scenario=body.scenario,
                                              transfer_cancelled=pending is not None, steps=steps)
            except TimeoutError:
                raise
            except Exception as exc:
                raise HTTPException(503, "Review unavailable. Start a new review.") from exc
            return receipt.result
    except TimeoutError as exc:
        raise HTTPException(504, "Review timed out. Start a new review.") from exc
    finally:
        limit.closed = True
        deadline.reset(token)
