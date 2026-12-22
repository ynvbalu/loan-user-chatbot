from dataclasses import replace
from fastapi import APIRouter, HTTPException, Request, Response
import logging
import re
import asyncio
from time import monotonic
from hashlib import sha256
from uuid import NAMESPACE_URL, UUID, uuid5

from src.api.review import EvidenceResponse, EvidenceStart, review_evidence
from src.config.pricing import RATES
from src.config import settings
from src.rag.strategy import SearchStrategy
from src.config.settings import LLM_MODEL, LLM_PROVIDER, PROMPT_VERSION, TURN_TIMEOUT_SECONDS
from src.core import backend_client as backend, financial_chat, retrieval_details
from src.core.models import (
    ChatResponse, ChatStatus, FinancialSource, PolicySearchOptions, RequestMetrics, StructuredChatResponse, UserInput,
)
from src.rag.mistral_embeddings import MAX_INPUT_BYTES
from src.core.token_usage import measure_tool, track_usage
from src.core.context import ContextLimitExceeded
from src.core.memory import (
    CONFIRM_SECONDS, Conversation, Reply, Turn, clear_conversation, conversation, current_turn,
)
from src.core.tools import execute_transfer
from src.core.agent import create_agent
from fastapi.responses import PlainTextResponse
from langchain_core.exceptions import ModelAuthenticationError

logger = logging.getLogger(__name__)
router = APIRouter()
UNCERTAIN = ("The change may have completed. Check current loan assignments or "
             "availability before retrying.")

# Create agent instance
agent_executor = create_agent()


@router.get("/financial/sources")
async def financial_sources(response: Response) -> tuple[FinancialSource, ...]:
    """Only advertise explicit document searches. No paid calls or index access."""
    response.headers["Cache-Control"] = "no-store"
    return financial_chat.sources()


@router.get("/policy/search-strategies")
async def policy_search_strategies(response: Response) -> PolicySearchOptions:
    """Advertise configured choices without loading models or touching a chat session."""
    response.headers["Cache-Control"] = "no-store"
    if not settings.RAG_ENABLED or not settings.RAG_SEARCH_SELECTOR_ENABLED:
        return PolicySearchOptions()
    return PolicySearchOptions(
        default=SearchStrategy.SEMANTIC,
        strategies=[strategy for strategy in SearchStrategy if strategy in settings.RAG_SEARCH_STRATEGIES],
    )


@router.post(
    "/process",
    response_class=PlainTextResponse,
    summary="Process Natural Language Request",
    description="""
    Process natural language requests for loan transfers and user information.
    
    This endpoint accepts natural language text and uses an AI agent to:
    - Transfer loans between users
    - Get user count information
    - Check user OOO status
    
    Examples of supported requests:
    - "Transfer loans from user1 to user2"
    - "Move user1's loans to user2"
    - "How many users are there?"
    - "Get me the total number of users"
    - "Is user1 OOO?"
    - "Check if user1 is out of office"
    """,
    responses={
        200: {
            "description": "Successful operation",
            "content": {
                "text/plain": {
                    "example": "Successfully transferred loans from user1 to user2"
                }
            }
        },
        400: {
            "description": "Invalid input or request format",
            "content": {
                "text/plain": {
                    "example": "Could not understand the request"
                }
            }
        },
        500: {
            "description": "Internal server error",
            "content": {
                "text/plain": {
                    "example": "An unexpected error occurred"
                }
            }
        }
    }
)
async def process_input(user_input: UserInput, response: Response = None, request: Request = None) -> str:
    reply, usage = await _measured_request(user_input, request)
    if response is not None:
        for name, value in usage.model_dump(exclude_none=True).items():
            response.headers["X-AI-" + name.replace("_", "-")] = str(value)
    return reply.answer


@router.post("/process/structured", response_model=StructuredChatResponse, tags=["process"])
async def process_structured(user_input: UserInput, request: Request = None) -> StructuredChatResponse:
    """Return the last tool outcome or conversational message, with usage for this request."""
    reply, usage = await _measured_request(user_input, request)
    outcome = reply.structured or ChatResponse(message=reply.answer, status="MESSAGE")
    return StructuredChatResponse(**outcome.model_dump(), metadata=usage,
                                  retrieval=reply.retrieval if settings.RAG_RETRIEVAL_DETAILS_ENABLED else None)


@router.post("/review/evidence", response_model=EvidenceResponse, tags=["review"])
async def review_public_document(body: EvidenceStart, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    reply, usage = await _measured_request(body, request)
    return EvidenceResponse(**reply.structured.model_dump(), metadata=usage, retrieval=reply.retrieval,
                            request_id=body.request_id, financial_source=body.financial_source,
                            steps=tuple(d.step for d in reply.supervisor), supervisor=reply.supervisor,
                            validation=reply.validation,
                            transfer_cancelled=reply.transfer_cancelled, replayed=reply.replayed)


async def _measured_request(user_input: UserInput | EvidenceStart, request: Request | None) -> tuple[Reply, RequestMetrics]:
    # Keep usage outside cached replies so a replay never reports the original spend.
    store = request.app.state.metrics if request is not None else None
    reply = None
    http_status = 500
    with track_usage(RATES.get((LLM_PROVIDER, LLM_MODEL))) as tracker:
        try:
            if isinstance(user_input, EvidenceStart):
                reply = await review_evidence(user_input, request)
            else:
                review_enabled = request is not None and request.app.state.review_graph is not None
                reply = await _process(user_input, review_enabled=review_enabled)
            http_status = 200
        except HTTPException as exc:
            http_status = exc.status_code
            raise
        finally:
            usage = tracker.snapshot()
            logger.info("Chat request metrics %s", usage.model_dump_json())
            if store is not None:
                result = reply.structured if reply else None
                replayed = reply.replayed if reply else False
                outcome = result.status if result else ("MESSAGE" if reply else "ERROR")
                # Bound the wait even if the worker pool or local disk is busy.
                try:
                    async with asyncio.timeout(0.5):
                        await asyncio.to_thread(
                            store.record, usage, provider=LLM_PROVIDER.value, model=LLM_MODEL,
                            prompt_version=(financial_chat.PROMPT_VERSION
                                            if user_input.financial_source else PROMPT_VERSION),
                            session_id=user_input.session_id,
                            outcome=outcome, http_status=http_status, replayed=replayed,
                            tool_used=result.tool_used if result and not replayed else None,
                        )
                except Exception as exc:
                    # Never retry a business action or disclose storage details.
                    logger.warning("Metrics unavailable (%s)", type(exc).__name__)
    return reply, usage


def _notice(fingerprint: bytes, message: str, status: ChatStatus) -> Reply:
    return Reply(fingerprint, message, ChatResponse(message=message, status=status))


def _timeout(fingerprint: bytes, scope: FinancialSource | None) -> Reply:
    message = ("Document search timed out. Send a new question to search again."
               if scope else "The request timed out. Please try again.")
    return _notice(fingerprint, message, "TIMEOUT")


async def _process(user_input: UserInput, *, review_enabled: bool = False) -> Reply:
    text = user_input.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Enter a message.")
    scope = user_input.financial_source
    if scope is not None:
        if scope not in financial_chat.sources():
            raise HTTPException(status_code=422, detail="Financial document search is disabled.")
        if user_input.search_strategy is not None:
            raise HTTPException(status_code=422, detail="Choose one document search mode.")
        if len(text.encode()) > MAX_INPUT_BYTES:
            raise HTTPException(status_code=422, detail="Please shorten the financial question.")
    strategy = user_input.search_strategy or SearchStrategy.SEMANTIC
    if user_input.search_strategy is not None and (
        not settings.RAG_ENABLED or strategy not in settings.RAG_SEARCH_STRATEGIES
    ):
        raise HTTPException(status_code=422, detail="This policy search strategy is disabled.")
    try:
        chat = conversation(user_input.session_id, user_input.request_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Chat is busy. Please try again.") from exc

    # Omitted and explicit semantic choices represent the same submission.
    mode = f"financial:{scope}" if scope else strategy.value
    fingerprint = sha256(f"{mode}\0{text}".encode()).digest()
    limit = backend.Deadline(backend.monotonic() + TURN_TIMEOUT_SECONDS)
    token = backend.deadline.set(limit)
    try:
        async with asyncio.timeout(TURN_TIMEOUT_SECONDS):
            return await _process_turn(user_input, text, chat, fingerprint, review_enabled)
    except TimeoutError:
        if limit.write_started:
            return _notice(fingerprint, UNCERTAIN, "UNCERTAIN")
        return _timeout(fingerprint, scope)
    finally:
        # A cancelled coroutine cannot stop a synchronous worker already running.
        limit.closed = True
        backend.deadline.reset(token)


async def _process_turn(user_input: UserInput, text: str, chat: Conversation, fingerprint: bytes,
                        review_enabled: bool) -> Reply:
    started = monotonic()

    async def answer(operation_id):
        # Match only stand-alone requests. Questions about review policy and
        # explicit financial searches retain their existing routes.
        if review_enabled and not user_input.financial_source and _REVIEW_REQUEST.fullmatch(text):
            chat.take_turn()
            return _notice(fingerprint, "Which document do you want to review? Choose Review file "
                           "to see what is available and start the review.", "NEEDS_INPUT")
        if not settings.RAG_RETRIEVAL_DETAILS_ENABLED:
            return await _answer(user_input, text, chat, operation_id, fingerprint)
        trace = retrieval_details.RetrievalTrace(started)
        token = retrieval_details.current.set(trace)
        try:
            result = await _answer(user_input, text, chat, operation_id, fingerprint)
            try:
                return replace(result, retrieval=trace.finish(result.structured))
            except ValueError:
                logger.warning("Omitted inconsistent retrieval details")
                return result
        finally:
            retrieval_details.current.reset(token)

    async with chat.serialized():
        backend.remaining()
        key = user_input.request_id
        if key is None:
            return await answer(None)

        # Check under the session lock, before removing a pending approval.
        if chat.review_receipt(key):
            raise HTTPException(status_code=409, detail="Request ID already used for a review.")
        previous = chat.replay(key)
        if previous:
            if previous.fingerprint != fingerprint:
                raise HTTPException(status_code=409, detail="Request ID already used for another message.")
            return replace(previous, replayed=True)

        operation_id = uuid5(NAMESPACE_URL, f"loan-chat/{user_input.session_id}/{key}")
        try:
            reply = await answer(operation_id)
        except (Exception, asyncio.CancelledError) as exc:
            # An interrupted write may still commit on the worker thread.
            limit = backend.deadline.get()
            if limit and limit.write_started:
                chat.record(key, _notice(fingerprint, UNCERTAIN, "UNCERTAIN"))
            elif user_input.financial_source and isinstance(exc, (TimeoutError, asyncio.CancelledError)):
                # A billable worker may outlive this request. Reserve the accepted
                # ID before releasing the lock, never while waiting for the lock.
                chat.record(key, _timeout(fingerprint, user_input.financial_source))
            raise
        chat.record(key, reply)
        return reply


_REVIEW_REQUEST = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?(?:start (?:a )?)?review"
    r"(?: (?:this|my|the|a))?(?: (?:business|home|personal))?(?: loan)?"
    r" (?:application|file|documents?)(?: please)?[.!?]*", re.I,
)


async def _answer(user_input: UserInput, text: str, chat: Conversation,
                  operation_id: UUID | None, fingerprint: bytes) -> Reply:
    outcome = None
    pending, previous_read_tool, needs_role = chat.take_turn()
    # This must precede confirmation parsing, even for a literal "yes". Never
    # include business history in a search or save extracts in future prompts.
    if user_input.financial_source:
        result = await asyncio.to_thread(financial_chat.search, text, user_input.financial_source)
        backend.remaining()
        return Reply(fingerprint, result.message, result)
    reply = text.casefold().rstrip("!.")
    if reply in {"yes", "confirm", "yes please", "yes, please", "confirm transfer"}:
        if not pending or monotonic() - pending.created >= CONFIRM_SECONDS:
            answer = "There is no pending transfer. Please specify the source and destination."
            outcome = ChatResponse(message=answer, status="NEEDS_INPUT")
        else:
            turn = Turn(text, operation_id=pending.operation_id)
            token = current_turn.set(turn)
            try:
                with measure_tool():
                    answer = await asyncio.to_thread(execute_transfer, pending.source, pending.destination)
                outcome = turn.outcome
            finally:
                current_turn.reset(token)
    elif reply in {"no", "cancel", "cancel transfer"} and pending:
        answer = "Transfer cancelled. No loans were moved."
        outcome = ChatResponse(message=answer, status="CANCELLED")
    elif re.search(r"\b(?:move|send|transfer)\s+(?:all\s+)?(?:funds|money)\b", text, re.I):
        answer = ("I can reassign loans, but I cannot move money. If you mean loan ownership, "
                  "say 'Assign all loans from SOURCE to DESTINATION' using the two usernames.")
        outcome = ChatResponse(message=answer, status="NEEDS_INPUT")
    else:
        if needs_role and settings.RAG_ENABLED:
            role = re.sub(r"^an? ", "", " ".join(text.lower().split()).rstrip(".!?"))
            if re.fullmatch(r"senior (?:loan )?officer|loan officer|operations lead", role):
                article = "an" if role == "operations lead" else "a"
                text = f"What is the maximum workload for {article} {role}?"
        history = list(chat.history.messages)
        turn = Turn(text, business=chat.business, operation_id=operation_id,
                    search_strategy=user_input.search_strategy or SearchStrategy.SEMANTIC,
                    previous_read_tool=previous_read_tool,
                    previous_question=history[-2].content if history else "")
        token = current_turn.set(turn)
        try:
            result = await agent_executor.ainvoke({
                "input": text, "chat_history": history,
                "reference_username": chat.business.username,
            })
            # AgentExecutor can convert a tool timeout into a generic stop message.
            backend.remaining()
        except TimeoutError:
            raise
        except ModelAuthenticationError:
            logger.error("Model authentication failed for %s", LLM_PROVIDER.value)
            limit = backend.deadline.get()
            if limit and limit.write_started:
                return _notice(fingerprint, UNCERTAIN, "UNCERTAIN")
            return _notice(fingerprint, f"The AI provider rejected the API key. Check "
                           f"{LLM_PROVIDER.key_name} and restart the Python service.", "ERROR")
        except ContextLimitExceeded:
            return _notice(fingerprint, "This request exceeds the chat token budget. Check any changes "
                           "before retrying with a shorter request.", "ERROR")
        except Exception as exc:
            logger.error("Chat processing failed (%s)", type(exc).__name__)
            raise HTTPException(status_code=500, detail="Chat processing failed.") from exc
        finally:
            current_turn.reset(token)
        answer = extract_answer(result)
        if turn.outcome and turn.outcome.tool_used == "search_loan_policies":
            chat.needs_workload_role = turn.needs_workload_role
            # Cache the reply for idempotency, but keep untrusted policy content
            # out of subsequent business prompts, references and write approvals.
            return Reply(fingerprint, turn.outcome.message, turn.outcome)
        chat.business = turn.next_business()
        chat.last_read_tool = turn.successful_user_lookup()
        if turn.proposal and user_input.session_id is None:
            answer = "Please specify both usernames: transfer all loans from SOURCE to DESTINATION."
            outcome = ChatResponse(message=answer, status="NEEDS_INPUT")
        else:
            chat.pending = turn.proposal
            outcome = turn.outcome

    chat.remember(text, answer)
    return Reply(fingerprint, answer, outcome)


@router.delete("/sessions/{session_id}", status_code=204)
async def reset_chat(session_id: UUID) -> None:
    """Forget the transcript and any unconfirmed transfer."""
    await clear_conversation(session_id)


def extract_answer(result) -> str:
    answer = (result.get("output") or result.get("message")) if isinstance(result, dict) else result
    if isinstance(answer, str) and answer.strip():
        return answer.strip()

    # A tool may already have changed data. Show its result without replaying the request.
    if isinstance(result, dict):
        for action, observation in reversed(result.get("intermediate_steps", [])):
            if action.tool != "_Exception" and isinstance(observation, str) and observation.strip():
                return observation.strip()
    raise HTTPException(status_code=502, detail="The assistant returned no answer.")
