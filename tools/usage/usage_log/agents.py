from __future__ import annotations

from collections.abc import Callable

from usage_log.catalog import SkillCatalog, prompt_skills

Occurrence = tuple[str, str, str]
PROMPT_HOOK_EVENTS = {"claude": "UserPromptSubmit"}


def events_for(agent: str, payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    parse = PAYLOAD_PARSERS.get(agent)
    if parse is None:
        return []
    return parse(payload, catalog)


def is_prompt(agent: str, payload: dict) -> bool:
    return agent in PROMPT_HOOK_EVENTS and (
        payload.get("hook_event_name") == PROMPT_HOOK_EVENTS[agent]
    )


def claude_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    hook_event = payload.get("hook_event_name")
    if hook_event == "SessionStart":
        return [("session", "", "")]
    if hook_event == "UserPromptSubmit":
        names = prompt_skills(payload.get("prompt", ""), catalog, bare=False)
        return [("skill", name, "user") for name in names]
    if hook_event == "PostToolUse":
        return claude_tool_events(payload, catalog)
    return []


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


PAYLOAD_PARSERS: dict[str, Callable[[dict, SkillCatalog], list[Occurrence]]] = {
    "claude": claude_events,
}
