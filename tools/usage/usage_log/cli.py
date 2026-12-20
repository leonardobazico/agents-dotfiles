import json
import os
import sys
from collections.abc import Mapping
from contextlib import suppress
from datetime import date
from pathlib import Path
from typing import TextIO

from usage_log import agents, store
from usage_log.catalog import SkillCatalog

USAGE_OFF_VARIABLE = "AGENTS_DOTFILES_USAGE_OFF"
REPO_ROOT = Path(__file__).resolve().parents[3]


def main(
    arguments: list[str],
    stdin: TextIO = sys.stdin,
    stdout: TextIO = sys.stdout,
    environ: Mapping[str, str] = os.environ,
) -> int:
    agent = arguments[0] if arguments else ""
    if not environ.get(USAGE_OFF_VARIABLE):
        with suppress(Exception):
            log_hook_payload(agent, stdin.read(), environ)
    stdout.write(agents.hooks_for(agent).reply)
    return 0


def log_hook_payload(agent: str, raw_payload: str, environ: Mapping[str, str]) -> None:
    payload = json.loads(raw_payload)
    catalog = SkillCatalog.from_home(Path(environ["HOME"]), REPO_ROOT)
    state = store.state_dir(environ)
    hooks = agents.hooks_for(agent)
    if repeats_last_prompt(hooks, payload, state):
        return
    observed = hooks.events(payload, catalog)
    occurrences = deduplicated(hooks, payload, observed, state)
    if not occurrences:
        return
    machine = store.machine_id(state)
    session = store.session_token(state, agent, hooks.session_id(payload))
    today = date.today().isoformat()
    for kind, name, invoked_by in occurrences:
        event = store.Event(today, machine, agent, session, kind, name, invoked_by)
        store.append(state, event)


def repeats_last_prompt(hooks: agents.AgentHooks, payload: dict, state: Path) -> bool:
    if hooks.continuation_prompt is None or not hooks.is_prompt(payload):
        return False
    session_key = store.session_key(hooks.session_id(payload))
    last_prompts = store.LastPrompts(state)
    return not last_prompts.replace(session_key, hooks.continuation_prompt(payload))


def deduplicated(
    hooks: agents.AgentHooks,
    payload: dict,
    occurrences: list[agents.Occurrence],
    state: Path,
) -> list[agents.Occurrence]:
    pending = store.Pending(state)
    session_key = store.session_key(hooks.session_id(payload))
    if hooks.is_prompt(payload):
        pending.remember(session_key, [name for _, name, _ in occurrences])
        return occurrences
    return [
        (kind, name, invoked_by)
        for kind, name, invoked_by in occurrences
        if not (invoked_by == "model" and pending.consume(session_key, name))
    ]
