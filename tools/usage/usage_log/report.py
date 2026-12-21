from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from typing import NamedTuple

from usage_log import rules, store
from usage_log.agents import AGENT_HOOKS
from usage_log.catalog import SkillCatalog

UNKNOWN_INVOKER = "unknown"
NO_INVOKER = "none"
NOT_MEASURED = "not measured"
NOT_WIRED = "not wired"
SUBAGENT_SESSIONS_NOTE = (
    "sessions include subagents: its payload cannot tell them apart."
)


class Window(NamedTuple):
    start: date
    end: date

    def holds(self, event: store.Event) -> bool:
        return str(self.start) <= event.date <= str(self.end)


@dataclass(frozen=True)
class Tracked:
    agents: tuple[str, ...]
    rules: list[rules.Rule]
    subagent_sessions: frozenset[str] = frozenset()
    skills: frozenset[str] = frozenset()

    @classmethod
    def installed(cls, catalog: SkillCatalog) -> Tracked:
        subagent_sessions = frozenset(
            agent
            for agent, hooks in AGENT_HOOKS.items()
            if hooks.sessions_include_subagents
        )
        return cls(
            tuple(AGENT_HOOKS),
            rules.load(rules.TABLE),
            subagent_sessions,
            catalog.names,
        )


def title(label: str, summarized: Window) -> str:
    return f"Usage summary {label} {summarized.start} to {summarized.end}"


def render(
    events: list[store.Event], summarized: Window, label: str, tracked: Tracked
) -> str:
    inside = [event for event in events if summarized.holds(event)]
    sections = [
        [f"# {title(label, summarized)}"],
        ["## Sessions", "", *sessions_table(inside, tracked.agents)],
        *subagent_session_notes(tracked),
        ["## Skills", "", *skills_table(inside, tracked.skills)],
        ["## Rule checks", "", *rule_checks_table(inside, tracked.rules)],
    ]
    return "\n\n".join("\n".join(section) for section in sections) + "\n"


def sessions_table(events: list[store.Event], agents: tuple[str, ...]) -> list[str]:
    sessions = Counter(event.agent for event in events if event.kind == "session")
    rows = [
        [agent, str(sessions[agent]) if agent in sessions else NOT_MEASURED]
        for agent in agents
    ]
    return markdown_table(["agent", "sessions"], rows)


def subagent_session_notes(tracked: Tracked) -> list[list[str]]:
    return [
        [f"{agent} {SUBAGENT_SESSIONS_NOTE}"]
        for agent in tracked.agents
        if agent in tracked.subagent_sessions
    ]


def skills_table(events: list[store.Event], allowlisted: frozenset[str]) -> list[str]:
    sessions_by_use: defaultdict[tuple[str, str, str], list[str]] = defaultdict(list)
    for event in events:
        if event.kind == "skill":
            invoked_by = event.invoked_by or UNKNOWN_INVOKER
            sessions_by_use[(event.agent, event.name, invoked_by)].append(event.session)
    used = [
        [*use, str(len(sessions)), str(len(set(sessions)))]
        for use, sessions in sessions_by_use.items()
    ]
    header = ["agent", "skill", "invoked by", "uses", "sessions with any use"]
    return markdown_table(header, sorted(used + unused_skills(events, allowlisted)))


def unused_skills(
    events: list[store.Event], allowlisted: frozenset[str]
) -> list[list[str]]:
    measured = {event.agent for event in events if event.kind == "session"}
    used = {(event.agent, event.name) for event in events if event.kind == "skill"}
    return [
        [agent, name, NO_INVOKER, "0", "0"]
        for agent in measured
        for name in allowlisted
        if (agent, name) not in used
    ]


def rule_checks_table(
    events: list[store.Event], tracked_rules: list[rules.Rule]
) -> list[str]:
    checks = Counter(event.name for event in events if event.kind == "rule-check")
    rows = [
        [
            rule.id,
            rule.enforcer,
            str(checks[rule.id]) if rule.reports_firing else NOT_WIRED,
        ]
        for rule in tracked_rules
    ]
    return markdown_table(["rule", "enforcer", "checks"], rows)


def markdown_table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [
        markdown_row(header),
        markdown_row(["--"] * len(header)),
        *map(markdown_row, rows),
    ]


def markdown_row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"
