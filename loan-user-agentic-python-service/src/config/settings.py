import os
from dotenv import load_dotenv
import logging

# Load environment variables
load_dotenv()

# API Settings
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
BASE_API_URL="http://localhost:8080"
LOAN_TRANSFER_API_URL = f"{BASE_API_URL}/api/loans/transfer"

# OpenAI Settings
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.6-terra")
OPENAI_TEMPERATURE = 1

# Local application ceiling, independent of the provider's maximum context.
CONTEXT_TOKEN_BUDGET = int(os.getenv("CONTEXT_TOKEN_BUDGET", "16384"))
OUTPUT_TOKEN_RESERVE = int(os.getenv("OUTPUT_TOKEN_RESERVE", "2048"))
MESSAGE_TOKEN_RESERVE = int(os.getenv("MESSAGE_TOKEN_RESERVE", "256"))
if min(CONTEXT_TOKEN_BUDGET, OUTPUT_TOKEN_RESERVE, MESSAGE_TOKEN_RESERVE) <= 0:
    raise ValueError("Context token budget and reserves must be positive")
if OUTPUT_TOKEN_RESERVE + MESSAGE_TOKEN_RESERVE >= CONTEXT_TOKEN_BUDGET:
    raise ValueError("Context token budget must exceed the combined reserves")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY environment variable is not set")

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
