from __future__ import annotations

from collections.abc import Callable

from usage_log.catalog import SkillCatalog

Occurrence = tuple[str, str, str]


def events_for(agent: str, payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    parse = PAYLOAD_PARSERS.get(agent)
    if parse is None:
        return []
    return parse(payload, catalog)


def claude_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    hook_event = payload.get("hook_event_name")
    if hook_event == "SessionStart":
        return [("session", "", "")]
    if hook_event == "PostToolUse" and payload.get("tool_name") == "Skill":
        return claude_skill_events(payload, catalog)
    return []


def claude_skill_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    name = catalog.resolve(payload.get("tool_input", {}).get("skill", ""))
    if name is None:
        return []
    invoked_by = "subagent" if payload.get("agent_id") else "model"
    return [("skill", name, invoked_by)]


PAYLOAD_PARSERS: dict[str, Callable[[dict, SkillCatalog], list[Occurrence]]] = {
    "claude": claude_events,
}
