"""Expand only the embedding input using model-selected titles and headings."""

import argparse
import json
from collections.abc import Callable, Iterable
from functools import partial

from langchain_core.messages import HumanMessage, SystemMessage

from src.core.prompt_loader import load_rewrite_prompt

from .chat import AnswerError, valid_completion
from .mistral_embeddings import MAX_INPUT_BYTES

PROMPT_VERSION = "v2"
Rewriter = Callable[[str, str, Iterable[tuple[str, str]]], tuple[str | None, dict]]


def add_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--rewrite-query", action="store_true",
                        help="With --live, allow one additional chat request to select policy headings")


def bind(model, budget) -> Rewriter:
    """Validate the template even on a preview, before filter inference can spend credits."""
    load_rewrite_prompt(PROMPT_VERSION)
    return partial(rewrite, model=model, budget=budget)


def _unique_fields(pairs: list[tuple]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate rewrite field")
    return fields


def _choice(reply, size: int) -> str | list[int] | None:
    if not valid_completion(reply) or not isinstance(reply.content, str) or len(reply.content) > 256:
        return None
    try:
        data = json.loads(reply.content, object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or set(data) != {"choice"}:
        return None
    value = data["choice"]
    if value in ("keep", "clarify"):
        return value
    if (isinstance(value, list) and 1 <= len(value) <= 2
            and all(type(i) is int and 1 <= i <= size for i in value)
            and len(set(value)) == len(value)):
        return value
    return None


def rewrite(question: str, when: str, headings: Iterable[tuple[str, str]], *,
            model, budget) -> tuple[str | None, dict]:
    """A None query asks for clarification before any embedding or database call."""
    from src.core.backend_client import remaining
    from src.core.context import ContextLimitExceeded, serialize

    topics = sorted(set(headings))
    catalog = {}
    for index, (title, heading) in enumerate(topics, 1):
        catalog.setdefault(title, {})[str(index)] = heading
    details = {"prompt_version": PROMPT_VERSION, "requests": 0, "tokens": None}
    messages = [
        SystemMessage(content=load_rewrite_prompt(PROMPT_VERSION).format(as_of=when)),
        HumanMessage(content=serialize({"catalog": catalog, "question": question})),
    ]
    try:
        budget.remaining_tokens(messages)
    except ContextLimitExceeded:
        remaining()
        return question, {**details, "status": "context_limit"}

    remaining()
    try:
        reply = model.invoke(messages, response_format={"type": "json_object"})
    except Exception:
        raise AnswerError("Query rewrite failed. Check provider usage before retrying") from None
    remaining()
    details.update(requests=1, tokens=(reply.usage_metadata or {}).get("total_tokens"))
    choice = _choice(reply, len(topics))
    if choice == "clarify":
        return None, {**details, "status": "clarify"}
    if not isinstance(choice, list):
        return question, {**details, "status": choice or "invalid_choice"}

    # Reconstruct locally. No free-form model output enters the embedding or answer.
    suffix = dict.fromkeys(term for i in choice for term in topics[i - 1])
    expanded = "\n".join([question, *suffix])
    if len(expanded.encode("utf-8")) > MAX_INPUT_BYTES:
        return question, {**details, "status": "embedding_limit"}
    return expanded, {**details, "status": "expanded", "topics": len(choice)}
