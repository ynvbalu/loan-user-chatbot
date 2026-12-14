"""Narrow a pre-authorized policy scope using local, exact metadata matches."""

import argparse
import json
import re
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage

from src.core.prompt_loader import PromptConfigError, load_filter_prompt

from .chat import AnswerError, client, valid_completion
from .vector_store import VectorPoint, VectorStoreError

FIELDS = ("document_id", "version", "department")
PROMPT_VERSION = "v1"


class FilterError(VectorStoreError):
    """Safe to report without the requested values or the provider reply."""


@dataclass(frozen=True)
class Filters:
    document_id: str | None = None
    version: str | None = None
    department: str | None = None
    infer: bool = False


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--document-id", help="Exact policy document ID")
    parser.add_argument("--version", help="Exact document revision, for example 2.0")
    parser.add_argument("--department", help="Exact department name")
    parser.add_argument("--infer-filters", action="store_true",
                        help="With --live, ask the chat provider to extract additional named constraints")


def from_args(args: argparse.Namespace) -> Filters:
    return Filters(args.document_id, args.version, args.department, args.infer_filters)


def _choices(points: dict[str, VectorPoint]) -> dict[str, list[str]]:
    return {field: sorted({point.payload[field] for point in points.values()}) for field in FIELDS}


def _canonical(values: dict, choices: dict[str, list[str]]) -> dict[str, str]:
    if not isinstance(values, dict) or not values.keys() <= set(FIELDS):
        raise FilterError("Unsupported metadata filter")
    result = {}
    for field, value in values.items():
        if not isinstance(value, str) or not value.strip() or len(value) > 128:
            raise FilterError("Expected a nonempty metadata string")
        matches = [item for item in choices[field] if item.casefold() == value.strip().casefold()]
        if len(matches) != 1:
            raise FilterError(f"Invalid or unavailable {field} for this policy scope")
        result[field] = matches[0]
    return result


def _unique(pairs: list[tuple]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise FilterError("Duplicate metadata field")
    return fields


def _mentioned(question: str, field: str, value: str) -> bool:
    prefix = r"\b(?:v|version\s+)" if field == "version" else r"(?<![\w-])"
    return bool(re.search(prefix + re.escape(value) + r"(?![\w-]|\.\d)", question, re.IGNORECASE))


def _propose(question: str, when: str, choices: dict) -> tuple[dict, int | None]:
    try:
        instructions = load_filter_prompt(PROMPT_VERSION).format(as_of=when)
        model, budget = client()
    except (PromptConfigError, AnswerError):
        raise FilterError("Check the filter prompt and chat configuration") from None
    from src.core.context import ContextLimitExceeded, serialize

    messages = [
        SystemMessage(content=instructions),
        HumanMessage(content=serialize({"question": question, "choices": choices})),
    ]
    try:
        budget.remaining_tokens(messages)
    except ContextLimitExceeded:
        raise FilterError("Filter request exceeds the input budget") from None
    try:
        reply = model.invoke(messages, response_format={"type": "json_object"})
    except Exception:
        raise FilterError("Filter request failed. Check provider usage before retrying") from None
    if not valid_completion(reply) or not isinstance(reply.content, str) or len(reply.content) > 1024:
        raise FilterError("Incomplete or invalid filter response")
    try:
        raw = json.loads(reply.content, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise FilterError("Malformed filter response") from None
    return _canonical(raw, choices), (reply.usage_metadata or {}).get("total_tokens")


def _matching(points: dict[str, VectorPoint], values: dict) -> dict[str, VectorPoint]:
    return {key: point for key, point in points.items()
            if all(point.payload[field] == value for field, value in values.items())}


def narrow(points: dict[str, VectorPoint], options: Filters, question: str, when: str,
           *, live: bool) -> tuple[dict[str, VectorPoint], dict]:
    """Apply exact user constraints first. Never fall back to a wider scope."""
    explicit = {k: getattr(options, k) for k in FIELDS if getattr(options, k) is not None}
    if explicit:
        explicit = _canonical(explicit, _choices(points))
        points = _matching(points, explicit)
    details = {
        "explicit": explicit, "inferred": {}, "inference_requested": options.infer,
        "requests": 0, "tokens": None,
    }
    if options.infer and live and points:
        choices = _choices(points)
        # No legal suggestion is possible without an explicit mention. Do not
        # spend a chat call or invite a guess based on topical similarity alone.
        named = {field: [value for value in values if _mentioned(question, field, value)]
                 for field, values in choices.items()}
        if not any(named.values()):
            details["skipped"] = "no_named_filter"
            return points, details
        proposed, tokens = _propose(question, when, choices)
        # Never let the model pick one side of a comparison or invent a constraint.
        if any(named[field] != [value] for field, value in proposed.items()):
            raise FilterError("Proposed filter must be uniquely named in the question")
        points = _matching(points, proposed)
        details.update(inferred=proposed, requests=1, tokens=tokens, prompt_version=PROMPT_VERSION)
    return points, details
