from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SKILL_NAME = re.compile(r"^[a-z0-9-]+(:[a-z0-9-]+)?$")
PLUGIN_NAMESPACES = ("pstack", "superpowers")
NOT_A_SKILL = "templates"


@dataclass(frozen=True)
class SkillCatalog:
    names: frozenset[str]

    @classmethod
    def from_home(cls, home: Path, repo_root: Path) -> SkillCatalog:
        candidates = plugin_skill_names(home) | repo_skill_names(repo_root)
        return cls(frozenset(name for name in candidates if SKILL_NAME.match(name)))

    def resolve(self, raw: str) -> str | None:
        return raw if raw in self.names else None


def plugin_skill_names(home: Path) -> set[str]:
    cache = home / ".claude" / "plugins" / "cache"
    return {
        f"{namespace}:{skill.name}"
        for namespace in PLUGIN_NAMESPACES
        for skill in cache.glob(f"*/{namespace}/*/skills/*")
        if skill.is_dir()
    }


def repo_skill_names(repo_root: Path) -> set[str]:
    skills = (repo_root / "shared" / "skills").glob("*")
    return {skill.name for skill in skills if skill.is_dir()} - {NOT_A_SKILL}
