import os
from dotenv import load_dotenv
import logging
from .provider import Provider

# Load environment variables
load_dotenv()

# API Settings
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
BASE_API_URL = os.getenv("LOAN_BACKEND_URL", "http://localhost:8080").rstrip("/")
LOAN_TRANSFER_API_URL = f"{BASE_API_URL}/api/loans/transfer"

LLM_PROVIDER = Provider.parse(os.getenv("LLM_PROVIDER", "openai"))
PROMPT_VERSION = os.getenv("PROMPT_VERSION", "v1")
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
    
    # Log that environment variables are loaded
    logger = logging.getLogger(__name__)
    logger.info("Environment variables loaded")
