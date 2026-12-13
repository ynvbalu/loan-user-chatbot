"""Build one chat client for both agent decisions and field extraction."""
from langchain_openai import ChatOpenAI

from src.config.provider import Provider
from src.core.token_usage import TokenCallback


def create_llm(provider: Provider, model: str, api_key: str, output_limit: int, *,
               timeout: float = 30) -> ChatOpenAI:
    if not api_key.strip():
        raise ValueError(f"{provider.key_name} is required")
    if provider is Provider.MISTRAL:
        return ChatOpenAI(
            model=model,
            api_key=api_key,
            timeout=timeout,
            max_retries=0,
            base_url="https://api.mistral.ai/v1",
            use_responses_api=False,
            stream_usage=False,
            callbacks=[TokenCallback()],
            temperature=0,
            # ChatOpenAI otherwise renames max_tokens to max_completion_tokens.
            extra_body={"max_tokens": output_limit},
        )
    if provider is not Provider.OPENAI:
        raise ValueError("Unsupported LLM provider")
    return ChatOpenAI(
        model=model,
        api_key=api_key,
        timeout=timeout,
        max_retries=0,
        stream_usage=True,
        callbacks=[TokenCallback()],
        temperature=1,
        max_tokens=output_limit,
        reasoning_effort="none" if model == "gpt-5.6-terra" else None,
    )
