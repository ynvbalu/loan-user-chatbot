import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from src.api.routes import router
from src.config.settings import PROMPT_VERSION, setup_logging

setup_logging()
logger = logging.getLogger(__name__)
logger.info("Active prompt version: %s", PROMPT_VERSION)

# Create FastAPI app with enhanced documentation
app = FastAPI(
    title="Loan User Agentic Service",
    description="""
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
    """,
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

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Include API routes
app.include_router(router, prefix="/api/v1", tags=["process"])


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default validation payload can echo the submitted text and session ID.
    return JSONResponse(status_code=422, content={"detail": "Check the message and session ID."})


@app.get("/health", tags=["health"])
async def health_check():
    """
    Health check endpoint to verify the service is running.
    
    Returns:
        dict: A simple status message
    """
    return {"status": "healthy", "message": "Service is running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=False, log_level="info")
