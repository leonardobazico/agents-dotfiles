from __future__ import annotations

import os
import re
from collections.abc import Callable

from usage_log.catalog import SkillCatalog, prompt_skills

Occurrence = tuple[str, str, str]
Parser = Callable[[dict, SkillCatalog], list[Occurrence]]
PROMPT_HOOK_EVENT = "UserPromptSubmit"
SHELL_WORD = r"[^\s'\"`;|&<>()]"
SKILL_MD_WORD = re.compile(rf"{SHELL_WORD}*SKILL\.md(?!{SHELL_WORD})")


def events_for(agent: str, payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    parse = PAYLOAD_PARSERS.get(agent)
    if parse is None:
        return []
    return parse(payload, catalog)


def is_prompt(agent: str, payload: dict) -> bool:
    return agent in PAYLOAD_PARSERS and (
        payload.get("hook_event_name") == PROMPT_HOOK_EVENT
    )


def hook_events(bare_sigil: str, tool_events: Parser) -> Parser:
    def events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
        hook_event = payload.get("hook_event_name")
        if hook_event == "SessionStart":
            return [("session", "", "")]
        if hook_event == PROMPT_HOOK_EVENT:
            names = prompt_skills(payload.get("prompt", ""), catalog, bare_sigil)
            return [("skill", name, "user") for name in names]
        if hook_event == "PostToolUse":
            return tool_events(payload, catalog)
        return []

    return events


def claude_tool_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    tool_input = payload.get("tool_input", {})
    resolvers = {
        "Skill": lambda: catalog.resolve(tool_input.get("skill", "")),
        "Read": lambda: catalog.resolve_path(tool_input.get("file_path", "")),
    }
    resolver = resolvers.get(payload.get("tool_name"))
    name = resolver() if resolver else None
    if name is None:
        return []
    invoked_by = "subagent" if payload.get("agent_id") else "model"
    return [("skill", name, invoked_by)]


def codex_tool_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    if payload.get("tool_name") != "Bash":
        return []
    command = payload.get("tool_input", {}).get("command", "")
    paths = (
        os.path.join(payload.get("cwd", ""), expand_home(word))
        for word in SKILL_MD_WORD.findall(command)
    )
    names = (catalog.resolve_path(path) for path in paths)
    return [("skill", name, "model") for name in dict.fromkeys(filter(None, names))]


def expand_home(word: str) -> str:
    return os.path.expandvars(os.path.expanduser(word))


PAYLOAD_PARSERS: dict[str, Parser] = {
    "claude": hook_events("/", claude_tool_events),
    "codex": hook_events("$", codex_tool_events),
}
