"""Load a complete, immutable set of trusted prompt templates at startup."""
import logging
import re
from functools import lru_cache
from pathlib import Path
from string import Formatter
from types import MappingProxyType
from typing import Mapping

logger = logging.getLogger(__name__)
PROMPT_ROOT = Path(__file__).resolve().parents[1] / "prompts"
_FIELDS = {
    "system": "reference",
    "transfer": "input_str",
    "check_ooo": "input_str",
    "check_loans": "input_str",
    "set_ooo": "input_str",
}


class PromptConfigError(ValueError):
    """An invalid template or version prevents startup."""


@lru_cache(maxsize=8)
def load_prompts(version: str, root: Path = PROMPT_ROOT) -> Mapping[str, str]:
    """Cache only validated templates. Never cache rendered user data."""
    return _load(version, root, _FIELDS)


@lru_cache(maxsize=8)
def load_rag_prompt(version: str, root: Path = PROMPT_ROOT / "rag") -> str:
    """Keep standalone policy instructions independent of agent startup."""
    return _load(version, root, {"answer": "as_of"})["answer"]


@lru_cache(maxsize=8)
def load_filter_prompt(version: str, root: Path = PROMPT_ROOT / "rag") -> str:
    return _load(version, root, {"filters": "as_of"})["filters"]


@lru_cache(maxsize=8)
def load_router_prompt(version: str, root: Path = PROMPT_ROOT / "rag") -> str:
    return _load(version, root, {"route": "choices"})["route"]


@lru_cache(maxsize=8)
def load_rewrite_prompt(version: str, root: Path = PROMPT_ROOT / "rag") -> str:
    return _load(version, root, {"rewrite": "as_of"})["rewrite"]


@lru_cache(maxsize=8)
def load_financial_check(version: str, root: Path = PROMPT_ROOT / "rag") -> str:
    return _load(version, root, {"financial_check": "choices"})["financial_check"]


def _load(version: str, root: Path, required: Mapping[str, str]) -> Mapping[str, str]:
    if not re.fullmatch(r"v[1-9][0-9]*", version):
        raise PromptConfigError("PROMPT_VERSION must be a version such as v1")

    templates = {}
    for name, expected in required.items():
        identifier = f"{version}/{name}"
        path = root / version / f"{name}.txt"
        try:
            if not path.resolve().is_relative_to(root.resolve()):
                raise PromptConfigError(f"Invalid path for prompt {identifier}")
            template = path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            raise PromptConfigError(f"Cannot read UTF-8 prompt {identifier}") from None

        try:
            fields = [(field, spec, conversion)
                      for _, field, spec, conversion in Formatter().parse(template)
                      if field is not None]
        except ValueError:
            raise PromptConfigError(f"Invalid braces in prompt {identifier}") from None
        if fields != [(expected, "", None)]:
            raise PromptConfigError(f"Prompt {identifier} requires exactly one {{{expected}}} field")
        templates[name] = template

    logger.info("Loaded prompts %s: %s", version, ", ".join(templates))
    return MappingProxyType(templates)
