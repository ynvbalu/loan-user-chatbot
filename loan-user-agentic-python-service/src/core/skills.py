"""Trusted local skill metadata and request-local selection."""
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
import re

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

SKILL_ROOT = Path(__file__).resolve().parents[1] / "skills"


class SkillError(ValueError):
    """A local skill definition is invalid."""


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    name: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=64)
    description: str = Field(min_length=1, max_length=200)
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    allowed_tools: tuple[str, ...] = Field(alias="allowed-tools", min_length=1)
    triggers: tuple[str, ...] = Field(min_length=1)
    priority: int = Field(default=0, strict=True, ge=0, le=100)


def _read(path: Path, root: Path, *, body: bool) -> str:
    if not path.resolve().is_relative_to(root):
        raise SkillError("Skill path outside the local skill directory")
    with path.open(encoding="utf-8") as stream:
        if stream.readline().strip() != "---":
            raise SkillError(f"Missing skill header in {path.parent.name}")
        header = []
        for line in stream:
            if line.strip() == "---":
                if body:
                    return stream.read().strip()
                if not any(line.strip() for line in stream):
                    raise SkillError(f"Empty skill instructions in {path.parent.name}")
                return "".join(header)
            header.append(line)
    raise SkillError(f"Unclosed skill header in {path.parent.name}")


@dataclass(frozen=True)
class Skill:
    meta: Metadata
    path: Path
    root: Path

    @cached_property
    def instructions(self) -> str:
        return _read(self.path, self.root, body=True)


def discover_skills(tools: set[str], root: Path = SKILL_ROOT) -> tuple[Skill, ...]:
    root = root.resolve()
    found = {}
    for path in sorted(root.glob("*/SKILL.md")):
        try:
            meta = Metadata.model_validate(yaml.safe_load(_read(path, root, body=False)))
        except (OSError, UnicodeError, yaml.YAMLError, ValidationError):
            raise SkillError(f"Invalid skill metadata in {path.parent.name}") from None
        if meta.name in found:
            raise SkillError(f"Duplicate skill name: {meta.name}")
        if meta.name != path.parent.name:
            raise SkillError(f"Skill name must match its directory: {path.parent.name}")
        if not set(meta.allowed_tools) <= tools:
            raise SkillError(f"Unknown tool in {meta.name}")
        if any(not phrase for phrase in meta.triggers):
            raise SkillError(f"Empty trigger in {meta.name}")
        found[meta.name] = Skill(meta, path, root)
    if not found:
        raise SkillError("No local skills found")
    return tuple(found.values())


def select_skills(skills: tuple[Skill, ...], text: str) -> tuple[Skill, ...]:
    """Only literal whole phrases match. A more specific workflow takes precedence."""
    normalized = " ".join(text.casefold().split())
    matches = [
        skill for skill in skills
        if any(re.search(rf"(?<!\w){re.escape(phrase.casefold())}(?!\w)", normalized)
               for phrase in skill.meta.triggers)
    ]
    priority = max((s.meta.priority for s in matches), default=0)
    return tuple(s for s in matches if s.meta.priority == priority)
