from fastapi import APIRouter, HTTPException
import logging
from src.core.models import UserInput, LoanTransferResponse, UserCountResponse
from src.core.agent import create_agent
from fastapi.responses import PlainTextResponse

logger = logging.getLogger(__name__)
router = APIRouter()

# Create agent instance
agent_executor = create_agent()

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
async def process_input(user_input: UserInput) -> str:
    """
    Process natural language input and perform the requested operation.
    
    Args:
        user_input (UserInput): The natural language input to process
        
    Returns:
        str: The result message of the operation
        
    Raises:
        HTTPException: If there's an error processing the request
    """
    try:
        logger.info(f"Processing input: {user_input.text}")
        result = await agent_executor.ainvoke({"input": user_input.text})
    except Exception as exc:
        logger.exception("Chat processing failed")
        raise HTTPException(status_code=500, detail="Chat processing failed.") from exc

    answer = (result.get("output") or result.get("message")) if isinstance(result, dict) else result
    if isinstance(answer, str) and answer.strip():
        return answer.strip()

    # A tool may already have changed data. Show its result without replaying the request.
    if isinstance(result, dict):
        for action, observation in reversed(result.get("intermediate_steps", [])):
            if action.tool != "_Exception" and isinstance(observation, str) and observation.strip():
                return observation.strip()
    raise HTTPException(status_code=502, detail="The assistant returned no answer.")
