"""Budget each model request without mutating the session transcript."""
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import tiktoken
from langchain_core.messages import BaseMessage, convert_to_openai_messages

from src.config.settings import (
    CONTEXT_TOKEN_BUDGET, MESSAGE_TOKEN_RESERVE, OPENAI_MODEL, OUTPUT_TOKEN_RESERVE,
)


class ContextLimitExceeded(Exception):
    """The required messages alone exceed the available input budget."""


def token_counter(model: str) -> Callable[[str], int]:
    try:
        encoding = tiktoken.encoding_for_model(model)
    except KeyError:
        # A byte-level tokenizer cannot emit more ordinary tokens than bytes.
        return lambda text: len(text.encode("utf-8"))
    return lambda text: len(encoding.encode_ordinary(text))


def serialize(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True)
class PromptBudget:
    input_limit: int
    count: Callable[[str], int]

    def message_cost(self, message: BaseMessage) -> int:
        # Include roles, tool call IDs, names and arguments, even for empty content.
        return self.count(serialize(convert_to_openai_messages(message)))

    def remaining_tokens(self, required: Sequence[BaseMessage], tool_tokens: int = 0) -> int:
        remaining = self.input_limit - tool_tokens - sum(map(self.message_cost, required))
        if remaining < 0:
            raise ContextLimitExceeded
        return remaining

    def select_history(
        self,
        history: Sequence[BaseMessage],
        required: Sequence[BaseMessage],
        tool_tokens: int = 0,
    ) -> list[BaseMessage]:
        remaining = self.remaining_tokens(required, tool_tokens)

        # Conversation.remember always appends one complete human/assistant pair.
        start = len(history)
        while start >= 2:
            cost = self.message_cost(history[start - 2]) + self.message_cost(history[start - 1])
            if cost > remaining:
                break
            remaining -= cost
            start -= 2
        return list(history[start:])


budget = PromptBudget(
    CONTEXT_TOKEN_BUDGET - OUTPUT_TOKEN_RESERVE - MESSAGE_TOKEN_RESERVE,
    token_counter(OPENAI_MODEL),
)
