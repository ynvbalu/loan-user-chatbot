import asyncio
import logging
from pathlib import Path
from textwrap import dedent

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from src.api.application import router as application_router
from src.api.metrics import router as metrics_router
from src.api.review import router as review_router
from src.api.routes import router
from src.config import settings
from src.config.provider import Provider
from src.config.settings import METRICS_DB_PATH, PROMPT_VERSION, setup_logging
from src.core.metrics_store import MetricsStore
from src.review import create_review_graph

setup_logging()
logger = logging.getLogger(__name__)
logger.info("Active prompt version: %s", PROMPT_VERSION)


async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default validation payload can echo the submitted text and session ID.
    return JSONResponse(status_code=422, content={"detail": "Check the message and session ID."})


async def health_check():
    """
    Health check endpoint to verify the service is running.

    Returns:
        dict: A simple status message
    """
    return {"status": "healthy", "message": "Service is running"}


def create_app(metrics_path: Path | None = METRICS_DB_PATH) -> FastAPI:
    app = FastAPI(
        title="Loan User Agentic Service",
        description=dedent("""
        A FastAPI-based service that uses LangChain with OpenAI or Mistral
        for loan transfer operations and user information queries.

        ## Features

        - Natural language processing for loan transfers
        - User count information
        - RESTful API endpoints
        - Configurable model provider

        ## Authentication

        The server requires a key for the selected provider. Keep it out of browser requests.

        ## Rate Limiting

        Model calls may incur charges with the selected provider.
        """),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        openapi_tags=[
            {
                "name": "process",
                "description": "Process natural language requests for loan transfers and user information"
            }
        ]
    )

    app.state.metrics = MetricsStore(metrics_path) if metrics_path is not None else None
    app.state.review_graph = create_review_graph()
    app.state.upload_slots = asyncio.Semaphore(2)
    app.state.extraction_graph = None
    app.state.policy_graph = None
    app.state.exception_graph = None
    app.state.evidence_graph = None
    if app.state.review_graph is not None:
        if settings.LLM_PROVIDER == Provider.MISTRAL:
            from src.review.extraction import ExtractionGraph
            from src.review.policy import PolicyGraph
            from src.review.exceptions import ExceptionGraph
            app.state.extraction_graph = ExtractionGraph()
            app.state.policy_graph = PolicyGraph()
            app.state.exception_graph = ExceptionGraph()
        from src.core import financial_chat
        if financial_chat.sources():
            from src.review.evidence import EvidenceGraph
            app.state.evidence_graph = EvidenceGraph()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Allows all origins
        allow_credentials=True,
        allow_methods=["*"],  # Allows all methods
        allow_headers=["*"],  # Allows all headers
    )

    # Include API routes
    app.include_router(router, prefix="/api/v1", tags=["process"])
    app.include_router(review_router, prefix="/api/v1")
    app.include_router(application_router, prefix="/api/v1")
    app.include_router(metrics_router, prefix="/api/v1", tags=["metrics"])
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.get("/health", tags=["health"])(health_check)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=False, log_level="info")
