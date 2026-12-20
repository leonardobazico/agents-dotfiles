from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass

from usage_log.catalog import SkillCatalog, prompt_skills

Occurrence = tuple[str, str, str]
Parser = Callable[[dict, SkillCatalog], list[Occurrence]]
PROMPT_HOOK_EVENT = "UserPromptSubmit"
SHELL_WORD = r"[^\s'\"`;|&<>()]"
SKILL_MD_WORD = re.compile(rf"{SHELL_WORD}*SKILL\.md(?!{SHELL_WORD})")
SIMPLE_COMMAND_SEPARATOR = re.compile(r"[|&;\n]+")
FILE_PRINTERS = frozenset({"cat", "sed", "head", "tail", "nl", "less", "bat", "awk"})
RTK_FILE_PRINTER = "read"
AGY_EMPTY_REPLY = "{}\n"


@dataclass(frozen=True)
class AgentHooks:
    events: Parser
    is_prompt: Callable[[dict], bool]
    session_id: Callable[[dict], str]
    reply: str = ""
    continuation_prompt: Callable[[dict], str] | None = None
    sessions_include_subagents: bool = False


def no_events(_payload: dict, _catalog: SkillCatalog) -> list[Occurrence]:
    return []


NO_HOOKS = AgentHooks(no_events, is_prompt=lambda _: False, session_id=lambda _: "")


def hooks_for(agent: str) -> AgentHooks:
    return AGENT_HOOKS.get(agent, NO_HOOKS)


def snake_case_hooks(
    bare_sigil: str, tool_events: Parser, sessions_include_subagents: bool = False
) -> AgentHooks:
    def events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
        hook_event = payload.get("hook_event_name")
        if hook_event == "SessionStart":
            return [("session", "", "")]
        if hook_event == PROMPT_HOOK_EVENT:
            prompt = payload.get("prompt", "")
            names = prompt_skills(prompt, catalog.resolve, bare_sigil)
            return [("skill", name, "user") for name in names]
        if hook_event == "PostToolUse":
            return tool_events(payload, catalog)
        return []

    return AgentHooks(
        events=events,
        is_prompt=lambda payload: payload.get("hook_event_name") == PROMPT_HOOK_EVENT,
        session_id=lambda payload: payload.get("session_id", ""),
        sessions_include_subagents=sessions_include_subagents,
    )


def claude_tool_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    tool_input = payload.get("tool_input", {})
    resolvers = {
        "Skill": lambda: catalog.resolve(tool_input.get("skill", "")),
        "Read": lambda: catalog.resolve_path(tool_input.get("file_path", "")),
    }
    invoked_by = "subagent" if payload.get("agent_id") else "model"
    return tool_occurrences(resolvers, payload.get("tool_name"), invoked_by)


def tool_occurrences(
    resolvers: dict[str, Callable[[], str | None]], tool: str, invoked_by: str
) -> list[Occurrence]:
    resolver = resolvers.get(tool)
    name = resolver() if resolver else None
    return [("skill", name, invoked_by)] if name else []


def codex_tool_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    if payload.get("tool_name") != "Bash":
        return []
    command = payload.get("tool_input", {}).get("command", "")
    paths = (
        os.path.join(payload.get("cwd", ""), expand_home(word))
        for word in printed_skill_md_words(command)
    )
    names = (catalog.resolve_path(path) for path in paths)
    return [("skill", name, "model") for name in dict.fromkeys(filter(None, names))]


def printed_skill_md_words(command: str) -> list[str]:
    return [
        word
        for simple_command in SIMPLE_COMMAND_SEPARATOR.split(command)
        if prints_a_file(simple_command)
        for word in SKILL_MD_WORD.findall(simple_command)
    ]


def prints_a_file(simple_command: str) -> bool:
    words = simple_command.split()
    if words[:1] == ["rtk"]:
        return words[1:2] == [RTK_FILE_PRINTER]
    return bool(words) and os.path.basename(words[0]) in FILE_PRINTERS


def expand_home(word: str) -> str:
    return os.path.expandvars(os.path.expanduser(word))


def agy_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    hook_event = payload.get("hookEventName")
    if hook_event == "PostToolUse":
        return agy_tool_events(payload, catalog)
    if hook_event == "SessionStart" and is_agy_top_level(payload):
        return [("session", "", "")]
    if is_agy_prompt(payload):
        prompt = payload.get("lastUserInput", "")
        names = prompt_skills(prompt, catalog.resolve_bare, "/")
        return [("skill", name, "user") for name in names]
    return []


def agy_tool_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    tool_call = payload.get("toolCall", {})
    if tool_call.get("name") != "read_file":
        return []
    name = catalog.resolve_path(tool_call.get("args", {}).get("Path", ""))
    if name is None:
        return []
    invoked_by = "model" if is_agy_top_level(payload) else "subagent"
    return [("skill", name, invoked_by)]


def is_agy_prompt(payload: dict) -> bool:
    return (
        payload.get("hookEventName") == "PreInvocation"
        and payload.get("invocationNum", 0) == 0
        and is_agy_top_level(payload)
    )


def agy_session_id(payload: dict) -> str:
    return payload.get("rootConversationId") or payload.get("conversationId", "")


def is_agy_top_level(payload: dict) -> bool:
    return payload.get("conversationId") == agy_session_id(payload)


def opencode_events(payload: dict, catalog: SkillCatalog) -> list[Occurrence]:
    event = payload.get("event")
    if event == "session.execution.started":
        return [] if payload.get("parentID") else [("session", "", "")]
    if event != "tool.execute.after":
        return []
    args = payload.get("args", {})
    path = os.path.join(payload.get("directory", ""), expand_home(args.get("path", "")))
    resolvers = {
        "skill": lambda: catalog.resolve_opencode(args.get("id", "")),
        "read": lambda: catalog.resolve_path(path),
    }
    invoked_by = "subagent" if payload.get("parentID") else "model"
    return tool_occurrences(resolvers, payload.get("tool"), invoked_by)


def opencode_session_id(payload: dict) -> str:
    return payload.get("parentID") or payload.get("sessionID", "")


AGENT_HOOKS: dict[str, AgentHooks] = {
    "claude": snake_case_hooks("/", claude_tool_events),
    "codex": snake_case_hooks("$", codex_tool_events, sessions_include_subagents=True),
    "agy": AgentHooks(
        agy_events,
        is_agy_prompt,
        agy_session_id,
        reply=AGY_EMPTY_REPLY,
        continuation_prompt=lambda payload: payload.get("lastUserInput", ""),
    ),
    "opencode": AgentHooks(
        opencode_events, is_prompt=lambda _: False, session_id=opencode_session_id
    ),
}
