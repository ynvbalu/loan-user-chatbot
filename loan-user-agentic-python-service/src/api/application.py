"""A local file check. Never pass file content or a filename to the chat agent."""

import asyncio
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from functools import partial
from hashlib import sha256
from time import monotonic
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response
from starlette.requests import ClientDisconnect

from src.config.settings import TURN_TIMEOUT_SECONDS
from src.core.context import ContextLimitExceeded
from src.core.memory import Conversation, ReviewReceipt, conversation, retained_review, retained_session
from src.core.turn_deadline import Deadline
from src.review import pdf_check
from src.review.application_fields import ExtractionResult, PageText
from src.review.brief import ReviewBrief, assemble_brief, checked_flags
from src.review.clarification import Change, Clarifications, ClarificationState, CurrencyMismatch, StaleRevision
from src.review.decisions import MAX_DECISIONS, BriefBinding, DecisionReceipt, DecisionRequest, PauseReceipt
from src.review.exception_models import ExceptionDraft, ExceptionResult
from src.review.flags import MAX_REPORTS, FlagReport, FlagResult, UnverifiedFlagPolicy, validated_reports
from src.review.holds import HoldRegister
from src.review.models import ApplicationResult, PdfCheck
from src.review.policy_models import PolicyRequest, PolicyResult

router = APIRouter(prefix="/review", tags=["review"])
NO_STORE = {"Cache-Control": "no-store"}


def _require_enabled(request: Request, response: Response):
    response.headers.update(NO_STORE)
    if request.app.state.review_graph is None:
        raise HTTPException(404, "File review is disabled.", headers=NO_STORE)
    # The chat API allows cross-origin requests. Only local browser pages may
    # upload training files, initiate paid extraction or retrieve evidence.
    origins = request.headers.getlist("origin")
    if origins and (len(origins) != 1 or not re.fullmatch(
            r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?", origins[0], re.I)):
        raise HTTPException(403, "Use the local application.", headers=NO_STORE)


@router.get("/application")
async def application_limits(request: Request, response: Response) -> dict[str, int]:
    _require_enabled(request, response)
    return {"max_bytes": pdf_check.MAX_BYTES, "max_pages": pdf_check.MAX_PAGES}


@router.get("/application/receipt")
async def recover_application(
    request: Request, response: Response,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(),
) -> ApplicationResult:
    """Recover only a completed result. A miss must never trigger another upload."""
    _require_enabled(request, response)
    try:
        async with asyncio.timeout(20):
            receipt = await retained_review(x_review_session, x_review_request)
    except TimeoutError as exc:
        raise HTTPException(504, "PDF check still pending.", headers=NO_STORE) from exc
    result = receipt.result if receipt else None
    if not isinstance(result, ApplicationResult) or result.request_id != x_review_request:
        raise HTTPException(410, "No saved PDF result.", headers=NO_STORE)
    return result.model_copy(update={"replayed": True})


async def _read_pdf(request: Request) -> bytes:
    length = request.headers.get("content-length")
    if length is not None:
        if not length.isascii() or not length.isdigit() or len(length) > 20:
            raise HTTPException(400, "Invalid file length.", headers=NO_STORE)
        if int(length) > pdf_check.MAX_BYTES:
            raise HTTPException(413, "File too large.", headers=NO_STORE)
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > pdf_check.MAX_BYTES:
            raise HTTPException(413, "File too large.", headers=NO_STORE)
        content.extend(chunk)
    if not content or (length is not None and int(length) != len(content)):
        raise HTTPException(422, "Empty or incomplete file.", headers=NO_STORE)
    return bytes(content)


def _parse(content: bytes, *args: str) -> bytes:
    # A separate interpreter lets us terminate slow parsers. Pass no service keys,
    # disable bytecode writes, and never forward parser warnings or tracebacks.
    proc = subprocess.run(
        [sys.executable, "-I", "-B", pdf_check.__file__, *args],
        input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env={k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ},
        timeout=8, check=True,
    )
    return proc.stdout


def _check_pdf(content: bytes) -> PdfCheck:
    return PdfCheck.model_validate_json(_parse(content))


def _read_pages(content: bytes) -> PageText:
    payload = _parse(content, "--extract")
    try:
        return PageText.model_validate_json(payload)
    except ValueError:
        if json.loads(payload) == {"outcome": "text_limit"}:
            raise ContextLimitExceeded from None
        raise


async def _parse_in_slot(worker, content: bytes):
    # Keep the slot until the bounded subprocess exits, even on cancellation.
    parser = asyncio.create_task(asyncio.to_thread(worker, content))
    try:
        return await asyncio.shield(parser)
    except asyncio.CancelledError:
        await asyncio.gather(parser, return_exceptions=True)
        raise


def _require_training_pdf(request: Request, confirmation: str):
    if confirmation != "true":
        raise HTTPException(422, "Confirm that this is a training file.", headers=NO_STORE)
    if (request.headers.get("content-type", "").lower() != "application/pdf"
            or request.headers.get("content-encoding", "identity").lower() != "identity"):
        raise HTTPException(415, "Send a single PDF.", headers=NO_STORE)


@router.post("/application")
async def validate_application(
    request: Request, response: Response,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(),
    x_training_only: str = Header(),
) -> ApplicationResult:
    _require_enabled(request, response)
    _require_training_pdf(request, x_training_only)
    try:
        chat = conversation(x_review_session)
    except RuntimeError as exc:
        raise HTTPException(503, "Chat is busy.", headers=NO_STORE) from exc

    try:
        async with asyncio.timeout(20), chat.serialized(), request.app.state.upload_slots:
            content = await _read_pdf(request)
            identity = "application:" + sha256(content).hexdigest()
            previous = chat.review_receipt(x_review_request)
            if chat.replay(x_review_request) or (previous and previous.scenario != identity):
                raise HTTPException(409, "Request ID already used.", headers=NO_STORE)
            if previous:
                if not isinstance(previous.result, ApplicationResult):
                    raise HTTPException(503, "Previous check stopped.", headers=NO_STORE)
                return previous.result.model_copy(update={"replayed": True})
            receipt = chat.reserve_review(x_review_request, identity)
            pending, _, _ = chat.take_turn()
            check = await _parse_in_slot(_check_pdf, content)
            result = ApplicationResult(request_id=x_review_request, byte_count=len(content),
                                       check=check, transfer_cancelled=pending is not None)
            receipt.result = result
            return result
    except ClientDisconnect as exc:
        raise HTTPException(400, "Upload interrupted.", headers=NO_STORE) from exc
    except (TimeoutError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(504, "PDF check timed out.", headers=NO_STORE) from exc
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise HTTPException(503, "Could not check the PDF.", headers=NO_STORE) from exc


def _require_extraction(request: Request, response: Response):
    _require_enabled(request, response)
    graph = request.app.state.extraction_graph
    if graph is None:
        raise HTTPException(404, "Extraction is disabled.", headers=NO_STORE)
    return graph


@router.get("/application/extract")
async def extraction_available(request: Request, response: Response):
    _require_extraction(request, response)
    return {"provider": "mistral", "input": "page_text"}


@router.get("/application/extract/receipt")
async def recover_extraction(
    request: Request, response: Response,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(),
    x_validation_request: UUID = Header(),
) -> ExtractionResult:
    _require_extraction(request, response)
    try:
        async with asyncio.timeout(TURN_TIMEOUT_SECONDS):
            receipt = await retained_review(x_review_session, x_review_request)
    except TimeoutError as exc:
        raise HTTPException(504, "Extraction pending.", headers=NO_STORE) from exc
    value = receipt.result if receipt else None
    if (not isinstance(value, ExtractionResult) or value.validation_id != x_validation_request
            or value.request_id != x_review_request):
        raise HTTPException(410, "No saved extraction.", headers=NO_STORE)
    return value.model_copy(update={"replayed": True, "model_calls": 0})


@router.post("/application/extract")
async def extract_application(
    request: Request, response: Response, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
    x_training_only: str = Header(), x_share_page_text: str = Header(default=""),
) -> ExtractionResult:
    graph = _require_extraction(request, response)
    _require_training_pdf(request, x_training_only)
    if x_share_page_text != "mistral":
        raise HTTPException(422, "Confirm sharing fictional page text with Mistral.", headers=NO_STORE)
    limit = Deadline(monotonic() + TURN_TIMEOUT_SECONDS)
    try:
        chat = conversation(x_review_session)
        async with asyncio.timeout(TURN_TIMEOUT_SECONDS), chat.serialized():
            async with request.app.state.upload_slots:
                content = await _read_pdf(request)
                digest = sha256(content).hexdigest()
                identity = f"extract-text:{x_validation_request}:{digest}"
                previous = chat.review_receipt(x_review_request)
                if chat.replay(x_review_request) or (previous and previous.scenario != identity):
                    raise HTTPException(409, "Request ID already used.", headers=NO_STORE)
                if previous:
                    if not isinstance(previous.result, ExtractionResult):
                        raise HTTPException(410, "No completed extraction.", headers=NO_STORE)
                    return previous.result.model_copy(update={"replayed": True, "model_calls": 0})
                check = chat.review_receipt(x_validation_request)
                if (not check or check.scenario != "application:" + digest
                        or not isinstance(check.result, ApplicationResult)
                        or check.result.request_id != x_validation_request
                        or check.result.check.outcome != "valid" or check.result.byte_count != len(content)):
                    raise HTTPException(409, "Validate the same PDF in this session first.", headers=NO_STORE)
                pages = check.result.check.pages
                receipt = chat.reserve_review(x_review_request, identity)
                pending, _, _ = chat.take_turn()
                source = await _parse_in_slot(_read_pages, content)
                if len(source.texts) != pages:
                    raise ValueError("Page count changed")
                del content
            state = await asyncio.to_thread(graph.run, source, x_review_session, x_review_request, limit)
            case = state["case"]
            if case.session_id != x_review_session or case.request_id != x_review_request:
                raise ValueError("Unexpected extraction result")
            result = ExtractionResult(request_id=x_review_request, validation_id=x_validation_request,
                                      byte_count=check.result.byte_count, pages=pages, fields=state["fields"],
                                      decisions=case.decisions, validation=case.summary(), model_calls=state["calls"],
                                      transfer_cancelled=pending is not None)
            receipt.result = result
            return result
    except HTTPException:
        raise
    except ContextLimitExceeded:
        raise HTTPException(413, "Too much text. Use a shorter training PDF.", headers=NO_STORE) from None
    except (TimeoutError, subprocess.TimeoutExpired):
        raise HTTPException(504, "Extraction timed out.", headers=NO_STORE) from None
    except ClientDisconnect:
        raise HTTPException(400, "Upload interrupted.", headers=NO_STORE) from None
    except Exception:
        raise HTTPException(503, "Unable to verify application fields.", headers=NO_STORE) from None
    finally:
        limit.closed = True


async def _clarifications(session: UUID, extraction: UUID, validation: UUID,
                          change: Change | None = None) -> Clarifications:
    try:
        async with asyncio.timeout(10), retained_session(session) as chat:
            receipt = chat.review_receipt(extraction) if chat else None
            source = receipt.result if receipt else None
            if (not chat or not receipt or not isinstance(source, ExtractionResult)
                    or source.request_id != extraction or source.validation_id != validation
                    or not source.fields or source.decisions[-1].step not in ("needs_evidence", "show_fields")):
                raise HTTPException(410, "No matching intake.", headers=NO_STORE)
            current = receipt.clarifications or ClarificationState()
            if change and receipt.current_decision and not receipt.current_decision.permits_edit("application"):
                raise HTTPException(409, "This review does not allow intake changes.", headers=NO_STORE)
            updated = current.apply(source, change) if change else current
            if updated is current:
                return current.view(source)
            result = updated.view(source, cancelled=chat.pending is not None)
            chat.take_turn()
            receipt.clarifications = updated
            receipt.policy_revision = None
            receipt.policy_result = None
            receipt.exception_started = False
            receipt.exception_result = None
            receipt.hold_register = None
            receipt.hold_digest = None
            receipt.flag_reports = ()
            receipt.flag_digest = None
            receipt.review_pause = None
            return result
    except StaleRevision:
        raise HTTPException(409, "Reload the latest answers.", headers=NO_STORE) from None
    except CurrencyMismatch:
        raise HTTPException(422, "currency_mismatch", headers=NO_STORE) from None
    except ValueError:
        raise HTTPException(422, "Check your answer.", headers=NO_STORE) from None
    except TimeoutError:
        raise HTTPException(504, "Review is busy.", headers=NO_STORE) from None


@router.get("/application/extract/clarifications")
async def read_clarifications(
    request: Request, response: Response, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> Clarifications:
    _require_extraction(request, response)
    return await _clarifications(x_review_session, x_review_request, x_validation_request)


@router.put("/application/extract/clarifications")
async def clarify_application(
    request: Request, response: Response, change: Change, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> Clarifications:
    _require_extraction(request, response)
    return await _clarifications(x_review_session, x_review_request, x_validation_request, change)


async def _exceptions(request: Request, session: UUID, limit: Deadline, chat: Conversation,
                      receipt: ReviewReceipt, verify: Callable[[], PolicyResult], recover: bool) -> ExceptionResult:
    verified = await asyncio.to_thread(verify)
    if recover or receipt.exception_started:
        if not receipt.exception_result:
            raise HTTPException(410, "No completed exception review.", headers=NO_STORE)
        saved = ExceptionResult.model_validate(receipt.exception_result)
        saved.check_against(verified, receipt.hold_register)
        return saved.model_copy(update={"replayed": True, "model_calls": 0, "transfer_cancelled": False})

    # A lost response or timeout cannot submit a second paid request for this revision.
    receipt.exception_started = True
    pending, _, _ = chat.take_turn()
    result = await asyncio.to_thread(request.app.state.exception_graph.checked_run,
                                     verified, session, limit, pending is not None)
    result = ExceptionResult.model_validate(result)
    # The session lock protects the receipt, but policy files can change during a model call.
    result.check_against(await asyncio.to_thread(verify))
    if result.transfer_cancelled != (pending is not None):
        raise ValueError("Unexpected turn status")
    receipt.exception_result = result
    return result


async def _apply_holds(request: Request, chat: Conversation, receipt: ReviewReceipt,
                       reference: str,
                       verify: Callable[[], PolicyResult], version: int) -> ExceptionResult:
    saved = receipt.exception_result
    if not saved or not saved.draft or not saved.draft.day_zero:
        raise HTTPException(422, "A complete exception draft is required.", headers=NO_STORE)
    current = receipt.hold_register.version if receipt.hold_register else 0
    async with request.app.state.upload_slots:
        content = await _read_pdf(request)
        digest = sha256(content).hexdigest()
        replay = version == current - 1 and digest == receipt.hold_digest
        if version != current and not replay:
            raise HTTPException(409, "Recover the latest register first.", headers=NO_STORE)
        if not replay:
            try:
                pages = await _parse_in_slot(_read_pages, content)
                register = HoldRegister.read(pages, reference, current + 1)
            except (ValueError, ContextLimitExceeded, subprocess.SubprocessError):
                raise HTTPException(422, "Check the training register and file reference.", headers=NO_STORE) from None

    verified = await asyncio.to_thread(verify)
    saved = ExceptionResult.model_validate(saved)
    saved.check_against(verified, receipt.hold_register)
    if replay:
        return saved.model_copy(update={"replayed": True, "model_calls": 0, "transfer_cancelled": False})
    if (receipt.current_decision and receipt.hold_register
            and register.same_evidence(receipt.hold_register)):
        raise HTTPException(422, "Supply the corrected register.", headers=NO_STORE)
    draft = ExceptionDraft.from_checklist(verified.checklist, register)
    result = ExceptionResult.model_validate(saved.model_copy(update={
        "draft": draft, "model_calls": 0, "transfer_cancelled": chat.pending is not None,
    }))
    result.check_against(verified, register)
    # Commit the replacement only after all checks, while holding the session lock.
    chat.take_turn()
    receipt.hold_register, receipt.hold_digest, receipt.exception_result = register, digest, result
    receipt.review_pause = None
    return result


async def _flags(request: Request, chat: Conversation, receipt: ReviewReceipt, reference: str,
                 verify: Callable[..., PolicyResult], version: int, *, recover: bool,
                 source: ExtractionResult, intake: Clarifications) -> FlagResult:
    saved = receipt.exception_result
    if not saved or not saved.draft:
        raise HTTPException(422, "Review the receipt evidence first.", headers=NO_STORE)
    reports = receipt.flag_reports
    current = len(reports)
    replay = recover
    if recover:
        if not reports:
            raise HTTPException(404, "No saved flag report.", headers=NO_STORE)
    else:
        async with request.app.state.upload_slots:
            content = await _read_pdf(request)
            digest = sha256(content).hexdigest()
            replay = version == current - 1 and digest == receipt.flag_digest
            if not replay and version != current:
                raise HTTPException(409, "Recover the latest flag report.", headers=NO_STORE)
            if not replay:
                if current >= MAX_REPORTS:
                    raise HTTPException(422, "This training review has reached the report limit.", headers=NO_STORE)
                try:
                    pages = await _parse_in_slot(_read_pages, content)
                    report = FlagReport.read(pages, reference)
                except (ValueError, ContextLimitExceeded, subprocess.SubprocessError):
                    raise HTTPException(422, "Check the training flag report and file reference.", headers=NO_STORE) from None

    # Read the policy library once after parsing, then recheck both specialists against it.
    from src.review.policy import Library

    library = Library()
    verified = await asyncio.to_thread(verify, library=library)
    ExceptionResult.model_validate(saved).check_against(verified, receipt.hold_register)
    checklist = verified.checklist
    if not replay:
        earliest = reports[-1].assessed if reports else checklist.application_date
        if receipt.current_decision and reports and report.same_evidence(reports[-1]):
            raise HTTPException(422, "Supply the corrected flag report.", headers=NO_STORE)
        if not earliest <= report.assessed <= checklist.as_of:
            raise HTTPException(422, "Check the report assessment date.", headers=NO_STORE)
        reports = (*reports, report)
    try:
        result = checked_flags(library.snapshot, reports, reference, verified, source, intake,
                               receipt.hold_register.version if receipt.hold_register else 0,
                               replayed=replay, cancelled=not replay and chat.pending is not None)
    except UnverifiedFlagPolicy:
        raise HTTPException(424, "Cannot confirm the flag policy.", headers=NO_STORE) from None
    if not replay:
        chat.take_turn()
        receipt.flag_reports, receipt.flag_digest = reports, digest
        receipt.review_pause = None
    return result


async def _review_action(chat: Conversation, receipt: ReviewReceipt, brief: ReviewBrief,
                         binding: BriefBinding | None) -> ReviewBrief | PauseReceipt | DecisionReceipt:
    """Called with the session locked and the current sources and versions rechecked."""
    extraction, validation = brief.policy.extraction_id, brief.policy.validation_id
    paused = receipt.review_pause
    current = brief.brief_id
    waiting = paused is not None and paused.binding.brief_id == current
    if binding is None:
        recorded = receipt.current_decision
        if recorded and recorded.choice.brief_id != current:
            raise HTTPException(412, "Reviewed evidence has changed.", headers=NO_STORE)
        return brief.model_copy(update={"decision": recorded.replay() if recorded else None,
                                        "awaiting_reviewer": waiting})
    if binding.brief_id != current:
        raise HTTPException(409, "The brief changed. Reopen it.", headers=NO_STORE)
    if not isinstance(binding, DecisionRequest):
        from src.review.human import ReviewPause

        if not waiting:
            paused = await asyncio.to_thread(ReviewPause, binding)
            if chat.review_receipt(extraction) is not receipt:
                raise HTTPException(410, "Review expired.", headers=NO_STORE)
        result = PauseReceipt(**paused.binding.model_dump(), extraction_id=extraction, validation_id=validation,
                              transfer_cancelled=not waiting and chat.pending is not None, replayed=waiting)
        if not waiting:
            chat.take_turn()
            receipt.review_pause = paused
        return result

    if not waiting or binding.pause_id != paused.binding.pause_id:
        raise HTTPException(409, "Reopen the current review decision.", headers=NO_STORE)
    if not brief.permits(binding):
        raise HTTPException(422, "This draft does not support that action.", headers=NO_STORE)
    # Detach before dispatch. A cancelled worker must never leave a consumed
    # checkpoint available to the next request. Reopening can start a fresh pause.
    receipt.review_pause = None
    choice = await asyncio.to_thread(paused.resume, binding)
    if chat.review_receipt(extraction) is not receipt:
        raise HTTPException(410, "Review expired.", headers=NO_STORE)
    outcome = DecisionReceipt(extraction_id=extraction, validation_id=validation, choice=choice,
                              transfer_cancelled=chat.pending is not None)
    chat.take_turn()
    receipt.reviewer_decisions[choice.decision_id] = outcome
    return outcome


async def _policy(request: Request, response: Response, session: UUID, extraction: UUID,
                  validation: UUID, revision: int, *,
                  mode: Literal["select", "recover", "verify", "exceptions", "recover_exceptions", "holds",
                                "flags", "recover_flags", "brief", "pause", "decision"],
                  version: int = 0, binding: BriefBinding | None = None,
                  ) -> PolicyResult | ExceptionResult | FlagResult | ReviewBrief | PauseReceipt | DecisionReceipt:
    _require_extraction(request, response)
    # FastAPI selects one scalar from repeated headers or query parameters.
    # Reject ambiguous bindings before reading a receipt or reserving a paid call.
    identifiers = ("x-review-session", "x-review-request", "x-validation-request")
    expected_query = [] if mode in ("select", "pause", "decision") else [str(revision)]
    if (any(len(request.headers.getlist(name)) != 1 for name in identifiers)
            or request.query_params.getlist("revision") != expected_query or revision < 1):
        raise HTTPException(422, "Specify each review identifier and revision once.", headers=NO_STORE)
    graph = request.app.state.policy_graph
    if mode in ("holds", "flags"):
        if (set(request.query_params) != {"revision", "version"} or version < 0
                or request.query_params.getlist("version") != [str(version)]
                or len(request.headers.getlist("x-training-only")) != 1
                or len(request.headers.getlist("content-type")) != 1):
            raise HTTPException(422, "Confirm one training register and version.", headers=NO_STORE)
        _require_training_pdf(request, request.headers["x-training-only"])
    if mode in ("exceptions", "recover_exceptions", "recover_flags", "brief"):
        if mode == "exceptions" and request.headers.getlist("x-share-exception-evidence") != ["mistral"]:
            raise HTTPException(422, "Confirm sharing the receipt names and rules with Mistral.", headers=NO_STORE)
        expected = {"revision", "hold_version", "flag_version"} if mode == "brief" else {"revision"}
        if set(request.query_params) != expected or request.headers.getlist("content-length") not in ([], ["0"]) or (
                "transfer-encoding" in request.headers):
            raise HTTPException(422, "Use only the saved revision.", headers=NO_STORE)
    if mode == "select" and request.headers.getlist("x-share-policy-product") != ["mistral"]:
        raise HTTPException(422, "Confirm sharing the training product with Mistral.", headers=NO_STORE)
    limit = Deadline(monotonic() + TURN_TIMEOUT_SECONDS)
    try:
        async with asyncio.timeout(TURN_TIMEOUT_SECONDS), retained_session(session) as chat:
            receipt = chat.review_receipt(extraction) if chat else None
            source = receipt.result if receipt else None
            if (not isinstance(source, ExtractionResult) or not source.fields
                    or source.request_id != extraction or source.validation_id != validation):
                raise HTTPException(410, "No matching intake.", headers=NO_STORE)
            # Check membership and expiry before any replay. A retry of an old correction
            # returns its original receipt without consuming a later chat turn.
            if isinstance(binding, DecisionRequest):
                saved = receipt.reviewer_decisions.get(binding.decision_id)
                if saved:
                    if saved.choice != binding:
                        raise HTTPException(409, "Decision ID already used.", headers=NO_STORE)
                    return saved.replay()
            if binding and (receipt.current_decision or len(receipt.reviewer_decisions) >= MAX_DECISIONS):
                raise HTTPException(409, "Reopen the latest review.", headers=NO_STORE)
            if mode in ("holds", "flags") and receipt.current_decision and not receipt.current_decision.permits_edit(mode):
                raise HTTPException(409, "This review does not allow that change.", headers=NO_STORE)
            current = receipt.clarifications or ClarificationState()
            if current.revision != revision:
                raise HTTPException(409, "Reload the latest answers.", headers=NO_STORE)
            intake = current.view(source)
            if intake.intake.status != "ready_for_policy":
                raise HTTPException(422, "Resolve intake evidence first.", headers=NO_STORE)
            if mode != "select" or receipt.policy_revision is not None:
                previous = receipt.policy_result
                if not previous or receipt.policy_revision != revision:
                    raise HTTPException(410, "No completed policy check.", headers=NO_STORE)
                if mode in ("brief", "pause", "decision"):
                    from src.review.policy import Library

                    register = receipt.hold_register
                    versions = {"hold_version": register.version if register else 0,
                                "flag_version": len(receipt.flag_reports)}
                    if binding:
                        stale = (binding.hold_version != versions["hold_version"]
                                 or binding.flag_version != versions["flag_version"])
                    else:
                        stale = any(request.query_params.getlist(k) != [str(v)] for k, v in versions.items())
                    if stale:
                        raise HTTPException(409, "Recheck the latest evidence.", headers=NO_STORE)
                    if previous.checklist and not receipt.exception_result:
                        raise HTTPException(422, "Review the receipt evidence first.", headers=NO_STORE)
                    try:
                        library = Library()
                        checked = (await asyncio.to_thread(graph.verify_saved, previous, source, intake, library=library)
                                   if previous.checklist else PolicyResult.model_validate(previous))
                        # Reserve one choice for closure. Reopening must reproduce the
                        # eligibility (and fingerprint) from before the saved choice.
                        recorded = receipt.current_decision
                        prior = len(receipt.reviewer_decisions) - int(recorded is not None)
                        brief = assemble_brief(source, intake, checked, receipt.exception_result, register,
                                               receipt.flag_reports, library.snapshot if checked.checklist else None,
                                               can_request_correction=prior < MAX_DECISIONS - 1)
                    except ValueError:
                        raise HTTPException(412, "Cannot confirm the review evidence.", headers=NO_STORE) from None
                    if chat.review_receipt(extraction) is not receipt:
                        raise HTTPException(410, "Review expired.", headers=NO_STORE)
                    return await _review_action(chat, receipt, brief, binding)
                if mode in ("verify", "exceptions", "recover_exceptions", "holds", "flags", "recover_flags"):
                    if not previous.checklist:
                        raise HTTPException(422, "No supported policy finding.", headers=NO_STORE)
                    try:
                        verify = partial(graph.verify_saved, previous, source, intake)
                        # Rebind recovered registers to the cited choice, even when both saved
                        # objects agree with each other. Neither object establishes file identity.
                        register = receipt.hold_register
                        index = next((a.evidence_index for a in intake.answers if a.key == "reference"), 0)
                        reference = next(f for f in source.fields if f.key == "reference").evidence[index].value
                        if register is not None:
                            if HoldRegister.model_validate(register).file_reference != reference:
                                raise ValueError("Register belongs to another application")
                        if mode == "holds":
                            return await _apply_holds(request, chat, receipt, reference, verify, version)
                        if mode in ("flags", "recover_flags"):
                            return await _flags(request, chat, receipt, reference, verify, version,
                                                recover=mode == "recover_flags", source=source, intake=intake)
                        if mode == "verify":
                            verified = await asyncio.to_thread(verify)
                            if receipt.exception_started:
                                status = "saved" if receipt.exception_result else "unavailable"
                                reports = receipt.flag_reports
                                if reports:
                                    if not receipt.exception_result or not receipt.exception_result.draft:
                                        raise ValueError("Missing exception draft")
                                    ExceptionResult.model_validate(receipt.exception_result).check_against(verified, register)
                                    reports = validated_reports(reports, reference, verified.checklist.application_date,
                                                                verified.checklist.as_of)
                                return verified.model_copy(update={"exception_status": status,
                                                                   "flag_version": len(reports),
                                                                   "flag_urgent": bool(reports and reports[-1].urgent),
                                                                   "hold_version": register.version if register else 0})
                            return verified
                        return await _exceptions(request, session, limit, chat, receipt, verify,
                                                 recover=mode == "recover_exceptions")
                    except ValueError:
                        raise HTTPException(412, "Cannot confirm the saved policy evidence.", headers=NO_STORE) from None
                return previous.model_copy(update={"replayed": True, "model_calls": 0, "transfer_cancelled": False})

            # Reserve before dispatch. A timeout cannot silently retry a paid call.
            receipt.policy_revision = revision
            pending, _, _ = chat.take_turn()
            result = await asyncio.to_thread(graph.checked_run, source, intake, session, limit, pending is not None)
            if (result.extraction_id != extraction or result.validation_id != validation
                    or result.revision != revision or result.replayed
                    or result.transfer_cancelled != (pending is not None)):
                raise ValueError("Mismatched policy receipt")
            receipt.policy_result = result
            return result
    except HTTPException:
        raise
    except TimeoutError:
        raise HTTPException(504, "Policy check timed out.", headers=NO_STORE) from None
    except Exception:
        raise HTTPException(503, "Unable to verify the training policy.", headers=NO_STORE) from None
    finally:
        limit.closed = True


@router.post("/application/extract/policy")
async def check_policy(
    request: Request, response: Response, check: PolicyRequest, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> PolicyResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, check.revision, mode="select")


@router.get("/application/extract/policy")
async def recover_policy(
    request: Request, response: Response, revision: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> PolicyResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="recover")


@router.get("/application/extract/policy/verify")
async def verify_policy(
    request: Request, response: Response, revision: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> PolicyResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="verify")


@router.get("/application/extract/policy/brief")
async def review_brief(
    request: Request, response: Response, revision: int, hold_version: int, flag_version: int,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> ReviewBrief:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="brief")


async def _require_unique_fields(request: Request, body: BriefBinding):
    if (request.query_params or len(request.headers.getlist("content-type")) != 1
            or request.headers["content-type"].split(";")[0].strip().lower() != "application/json"
            or len(json.loads(await request.body(), object_pairs_hook=list)) != len(type(body).model_fields)):
        raise HTTPException(422, "Submit each review field once.", headers=NO_STORE)


@router.post("/application/extract/policy/brief/pause")
async def pause_brief(
    request: Request, response: Response, binding: BriefBinding,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> PauseReceipt:
    await _require_unique_fields(request, binding)
    return await _policy(request, response, x_review_session, x_review_request, x_validation_request,
                         binding.revision, mode="pause", binding=binding)


@router.post("/application/extract/policy/brief/decision")
async def decide_brief(
    request: Request, response: Response, decision: DecisionRequest,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> DecisionReceipt:
    """Only the explicit reviewer control can submit a decision. No model or loan tools."""
    await _require_unique_fields(request, decision)
    return await _policy(request, response, x_review_session, x_review_request, x_validation_request,
                         decision.revision, mode="decision", binding=decision)


@router.post("/application/extract/policy/exceptions")
async def review_exceptions(
    request: Request, response: Response, revision: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> ExceptionResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="exceptions")


@router.get("/application/extract/policy/exceptions")
async def recover_exceptions(
    request: Request, response: Response, revision: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> ExceptionResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="recover_exceptions")


@router.put("/application/extract/policy/exceptions/holds")
async def replace_holds(
    request: Request, response: Response, revision: int, version: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> ExceptionResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="holds", version=version)


@router.put("/application/extract/policy/exceptions/flags")
async def reconcile_flags(
    request: Request, response: Response, revision: int, version: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> FlagResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="flags", version=version)


@router.get("/application/extract/policy/exceptions/flags")
async def recover_flags(
    request: Request, response: Response, revision: int, x_review_session: UUID = Header(),
    x_review_request: UUID = Header(), x_validation_request: UUID = Header(),
) -> FlagResult:
    return await _policy(request, response, x_review_session, x_review_request,
                         x_validation_request, revision, mode="recover_flags")
