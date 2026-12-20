from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

SKILL_NAME = re.compile(r"^[a-z0-9-]+(:[a-z0-9-]+)?$")
PLUGIN_NAMESPACES = ("pstack", "superpowers")
PLUGIN_SKILL_PATTERNS = (
    ".claude/plugins/cache/*/{namespace}/*/skills",
    ".codex/plugins/cache/*/{namespace}/*/skills",
    ".gemini/config/plugins/{namespace}/skills",
    ".cache/opencode/npm/git-{namespace}-*/*/node_modules/{namespace}/skills",
)
OPENCODE_SKILLS = ".config/opencode/skills"
OPENCODE_PSTACK_LISTING = ".config/opencode/pstack/installed-skills.txt"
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
    opencode_pstack: frozenset[str] = frozenset()

    @classmethod
    def from_home(cls, home: Path, repo_root: Path) -> SkillCatalog:
        folders = plugin_skill_folders(home) + repo_skill_folders(repo_root)
        opencode_pstack = opencode_pstack_skills(home)
        candidates = {
            f"{prefix}{skill.name}"
            for folder, prefix in folders
            for skill in folder.glob("*")
            if skill.is_dir()
        } - {NOT_A_SKILL}
        candidates |= {f"pstack:{skill}" for skill in opencode_pstack}
        names = frozenset(name for name in candidates if SKILL_NAME.match(name))
        return cls(names, folders + opencode_skill_folders(home), opencode_pstack)

    def resolve(self, raw: str) -> str | None:
        return raw if raw in self.names else None

    def resolve_opencode(self, raw: str) -> str | None:
        listed = f"pstack:{raw}" if raw in self.opencode_pstack else ""
        candidates = (listed, raw, f"superpowers:{raw}")
        return next((name for name in candidates if name in self.names), None)

    def resolve_bare(self, raw: str) -> str | None:
        if raw in self.names:
            return raw
        plugin_names = [name for name in self.names if name.endswith(f":{raw}")]
        return plugin_names[0] if len(plugin_names) == 1 else None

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
        for pattern in PLUGIN_SKILL_PATTERNS
        for namespace in PLUGIN_NAMESPACES
        for folder in home.glob(pattern.format(namespace=namespace))
        if folder.is_dir()
    )


def opencode_pstack_skills(home: Path) -> frozenset[str]:
    listing = home / OPENCODE_PSTACK_LISTING
    if not listing.is_file():
        return frozenset()
    return frozenset(
        skill
        for skill in listing.read_text().split()
        if SKILL_NAME.match(skill) and (home / OPENCODE_SKILLS / skill).is_dir()
    )


def opencode_skill_folders(home: Path) -> tuple[SkillFolder, ...]:
    return ((Path(os.path.realpath(home / OPENCODE_SKILLS)), "pstack:"),)


def repo_skill_folders(repo_root: Path) -> tuple[SkillFolder, ...]:
    return ((Path(os.path.realpath(repo_root / "shared" / "skills")), ""),)


def prompt_skills(
    prompt: str, resolve: Callable[[str], str | None], bare_sigil: str
) -> list[str]:
    named = (
        name
        for sigil, name in PROMPT_SKILL.findall(prompt)
        if ":" in name or sigil == bare_sigil
    )
    return list(dict.fromkeys(filter(None, map(resolve, named))))
