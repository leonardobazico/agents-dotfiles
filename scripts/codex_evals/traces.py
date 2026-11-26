import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    command: str
    output: str


@dataclass(frozen=True)
class Trace:
    commands: list[Command]
    final_message: str
    events_jsonl: str


def completed_items(events_jsonl: str) -> list[dict]:
    events = [json.loads(line) for line in events_jsonl.splitlines() if line.strip()]
    return [e["item"] for e in events if e.get("type") == "item.completed"]


def parse_trace(events_jsonl: str) -> Trace:
    items = completed_items(events_jsonl)
    commands = [
        Command(item["command"], item.get("aggregated_output", ""))
        for item in items
        if item.get("type") == "command_execution"
    ]
    messages = [item["text"] for item in items if item.get("type") == "agent_message"]
    return Trace(commands, messages[-1] if messages else "", events_jsonl)


def skill_loaded(trace: Trace, skill_name: str) -> bool:
    skill_file = f"{skill_name}/SKILL.md"
    skill_frontmatter = f"name: {skill_name}"
    return any(
        skill_file in command.command and skill_frontmatter in command.output
        for command in trace.commands
    )
