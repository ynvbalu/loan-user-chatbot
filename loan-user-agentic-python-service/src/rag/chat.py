"""Lazy chat configuration shared by standalone policy commands."""


class AnswerError(Exception):
    """A safe diagnostic independent of provider exceptions and raw model replies."""


def client():
    # Local previews and dense search work without chat credentials.
    try:
        from src.config import settings
        from src.core.context import budget
        from src.core.llm_factory import create_llm

        model = create_llm(settings.LLM_PROVIDER, settings.LLM_MODEL, settings.LLM_API_KEY,
                           settings.OUTPUT_TOKEN_RESERVE, timeout=settings.MODEL_TIMEOUT_SECONDS)
        return model, budget
    except (ValueError, RuntimeError, OSError):
        raise AnswerError("Check the selected chat provider, credentials and token budget") from None


def valid_completion(reply) -> bool:
    return not (reply.tool_calls or reply.invalid_tool_calls or reply.additional_kwargs.get("refusal")
                or reply.response_metadata.get("finish_reason") not in (None, "stop"))
