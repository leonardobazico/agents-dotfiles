from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

SKILL_NAME = re.compile(r"^[a-z0-9-]+(:[a-z0-9-]+)?$")
PLUGIN_NAMESPACES = ("pstack", "superpowers")
PLUGIN_CACHES = (".claude/plugins/cache", ".codex/plugins/cache")
NOT_A_SKILL = "templates"
SKILL_FILE = "SKILL.md"
PROMPT_SKILL = re.compile(
    r"(?<![^\s(\[{\"'`])"
    r"([/$])([a-z0-9-]+(?::[a-z0-9-]+)?)"
    r"(?=$|\s|[.,;:!?)\]}\"'`](?:\s|$))"
)

SkillFolder = tuple[Path, str]


@dataclass(frozen=True)
class SkillCatalog:
    names: frozenset[str]
    folders: tuple[SkillFolder, ...]

    @classmethod
    def from_home(cls, home: Path, repo_root: Path) -> SkillCatalog:
        folders = plugin_skill_folders(home) + repo_skill_folders(repo_root)
        candidates = {
            f"{prefix}{skill.name}"
            for folder, prefix in folders
            for skill in folder.glob("*")
            if skill.is_dir()
        } - {NOT_A_SKILL}
        names = frozenset(name for name in candidates if SKILL_NAME.match(name))
        return cls(names, folders)

    def resolve(self, raw: str) -> str | None:
        return raw if raw in self.names else None

    def resolve_path(self, path: str) -> str | None:
        skill_file = Path(os.path.realpath(path))
        if skill_file.name != SKILL_FILE:
            return None
        prefix = dict(self.folders).get(skill_file.parent.parent)
        if prefix is None:
            return None
        return self.resolve(f"{prefix}{skill_file.parent.name}")


def plugin_skill_folders(home: Path) -> tuple[SkillFolder, ...]:
    return tuple(
        (Path(os.path.realpath(folder)), f"{namespace}:")
        for cache in PLUGIN_CACHES
        for namespace in PLUGIN_NAMESPACES
        for folder in (home / cache).glob(f"*/{namespace}/*/skills")
        if folder.is_dir()
    )


def repo_skill_folders(repo_root: Path) -> tuple[SkillFolder, ...]:
    return ((Path(os.path.realpath(repo_root / "shared" / "skills")), ""),)


def prompt_skills(prompt: str, catalog: SkillCatalog, bare_sigil: str) -> list[str]:
    named = (
        name
        for sigil, name in PROMPT_SKILL.findall(prompt)
        if ":" in name or sigil == bare_sigil
    )
    return list(dict.fromkeys(name for name in named if catalog.resolve(name)))
