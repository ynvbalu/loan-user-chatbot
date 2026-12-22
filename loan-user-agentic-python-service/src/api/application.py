"""A local file check. Never pass file content or a filename to the chat agent."""

import asyncio
import os
import subprocess
import sys
from hashlib import sha256
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response
from starlette.requests import ClientDisconnect

from src.core.memory import conversation, retained_review
from src.review import pdf_check
from src.review.models import ApplicationResult, PdfCheck

router = APIRouter(prefix="/review", tags=["review"])
NO_STORE = {"Cache-Control": "no-store"}


def _require_enabled(request: Request, response: Response):
    response.headers.update(NO_STORE)
    if request.app.state.review_graph is None:
        raise HTTPException(404, "File review is disabled.", headers=NO_STORE)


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


def _check_pdf(content: bytes) -> PdfCheck:
    # A separate interpreter lets us terminate slow parsers. Pass no service keys,
    # disable bytecode writes, and never forward parser warnings or tracebacks.
    proc = subprocess.run(
        [sys.executable, "-I", "-B", pdf_check.__file__],
        input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env={k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ},
        timeout=8, check=True,
    )
    return PdfCheck.model_validate_json(proc.stdout)


@router.post("/application")
async def validate_application(
    request: Request, response: Response,
    x_review_session: UUID = Header(), x_review_request: UUID = Header(),
    x_training_only: str = Header(),
) -> ApplicationResult:
    _require_enabled(request, response)
    if x_training_only != "true":
        raise HTTPException(422, "Confirm that this is a training file.", headers=NO_STORE)
    if (request.headers.get("content-type", "").lower() != "application/pdf"
            or request.headers.get("content-encoding", "identity").lower() != "identity"):
        raise HTTPException(415, "Send a single PDF.", headers=NO_STORE)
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
            # Cancelling a to_thread await does not stop its subprocess. Keep
            # the slot until the bounded worker exits, even on request timeout.
            parser = asyncio.create_task(asyncio.to_thread(_check_pdf, content))
            try:
                check = await asyncio.shield(parser)
            except asyncio.CancelledError:
                await asyncio.gather(parser, return_exceptions=True)
                raise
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
