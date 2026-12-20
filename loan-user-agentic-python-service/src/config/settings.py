import math
import os
from pathlib import Path
from dotenv import load_dotenv
import logging
from .provider import Provider
from src.rag.strategy import enabled_strategies

# Load environment variables
load_dotenv()

# Relative paths are resolved from the service, independent of the launcher directory.
SERVICE_ROOT = Path(__file__).resolve().parents[2]
METRICS_DB_PATH = SERVICE_ROOT / os.getenv("METRICS_DB_PATH", "var/metrics.sqlite3")

# API Settings
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
BASE_API_URL = os.getenv("LOAN_BACKEND_URL", "http://localhost:8080").rstrip("/")
LOAN_TRANSFER_API_URL = f"{BASE_API_URL}/api/loans/transfer"

LLM_PROVIDER = Provider.parse(os.getenv("LLM_PROVIDER", "openai"))
PROMPT_VERSION = os.getenv("PROMPT_VERSION", "v1")
FINANCIAL_CHAT_ENABLED = os.getenv("FINANCIAL_CHAT_ENABLED", "false").strip().casefold() == "true"
RAG_ENABLED = os.getenv("RAG_ENABLED", "false").strip().casefold() == "true"
RAG_SEARCH_STRATEGIES = enabled_strategies(os.getenv("RAG_SEARCH_STRATEGIES", "semantic"))
RAG_SEARCH_SELECTOR_ENABLED = os.getenv("RAG_SEARCH_SELECTOR_ENABLED", "false").strip().casefold() == "true"
RAG_RETRIEVAL_DETAILS_ENABLED = os.getenv("RAG_RETRIEVAL_DETAILS_ENABLED", "false").strip().casefold() == "true"
RAG_DYNAMIC_ROUTING = os.getenv("RAG_DYNAMIC_ROUTING", "false").strip().casefold() == "true"
RAG_QUERY_REWRITE = os.getenv("RAG_QUERY_REWRITE", "false").strip().casefold() == "true"
RAG_ANSWER_VERSION = os.getenv("RAG_ANSWER_VERSION", "v2").strip()
if RAG_ENABLED and RAG_ANSWER_VERSION not in ("v2", "v4", "v5", "v6"):
    raise ValueError("RAG_ANSWER_VERSION must be v2, v4, v5 or v6 for policy chat")
LLM_MODEL = os.getenv(f"{LLM_PROVIDER.name}_MODEL", LLM_PROVIDER.default_model).strip()
if not LLM_MODEL:
    raise ValueError(f"{LLM_PROVIDER.name}_MODEL cannot be empty")
LLM_API_KEY = os.getenv(LLM_PROVIDER.key_name, "").strip()
if not LLM_API_KEY:
    raise ValueError(f"{LLM_PROVIDER.key_name} environment variable is not set")

# Local application ceiling, independent of the provider's maximum context.
CONTEXT_TOKEN_BUDGET = int(os.getenv("CONTEXT_TOKEN_BUDGET", "16384"))
OUTPUT_TOKEN_RESERVE = int(os.getenv("OUTPUT_TOKEN_RESERVE", "2048"))
MESSAGE_TOKEN_RESERVE = int(os.getenv("MESSAGE_TOKEN_RESERVE", "256"))
if min(CONTEXT_TOKEN_BUDGET, OUTPUT_TOKEN_RESERVE, MESSAGE_TOKEN_RESERVE) <= 0:
    raise ValueError("Context token budget and reserves must be positive")
if OUTPUT_TOKEN_RESERVE + MESSAGE_TOKEN_RESERVE >= CONTEXT_TOKEN_BUDGET:
    raise ValueError("Context token budget must exceed the combined reserves")


def _seconds(name: str, default: int) -> float:
    value = float(os.getenv(name, str(default)))
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return value


BACKEND_CONNECT_SECONDS = _seconds("BACKEND_CONNECT_SECONDS", 3)
BACKEND_READ_SECONDS = _seconds("BACKEND_READ_SECONDS", 10)
MODEL_TIMEOUT_SECONDS = _seconds("MODEL_TIMEOUT_SECONDS", 30)
TURN_TIMEOUT_SECONDS = _seconds("TURN_TIMEOUT_SECONDS", 60)
BACKEND_READ_ATTEMPTS = int(os.getenv("BACKEND_READ_ATTEMPTS", "3"))
AGENT_MAX_ITERATIONS = int(os.getenv("AGENT_MAX_ITERATIONS", "3"))
if min(BACKEND_READ_ATTEMPTS, AGENT_MAX_ITERATIONS) < 1:
    raise ValueError("Attempt and iteration limits must be positive")


def setup_logging():
    """Configure logging for the application."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Set specific log levels for different modules
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    
    # Access lines contain session IDs on DELETE. Suppress HTTP client traces too.
    for name in ("uvicorn.access", "urllib3", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)

    # Log that environment variables are loaded
    logger = logging.getLogger(__name__)
    logger.info("Environment variables loaded")
