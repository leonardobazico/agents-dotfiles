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
    environ: Mapping[str, str] = os.environ,
) -> int:
    if environ.get(USAGE_OFF_VARIABLE):
        return 0
    with suppress(Exception):
        log_hook_payload(arguments[0], stdin.read(), environ)
    return 0


def log_hook_payload(agent: str, raw_payload: str, environ: Mapping[str, str]) -> None:
    payload = json.loads(raw_payload)
    catalog = SkillCatalog.from_home(Path(environ["HOME"]), REPO_ROOT)
    state = store.state_dir(environ)
    observed = agents.events_for(agent, payload, catalog)
    occurrences = deduplicated(agent, payload, observed, state)
    if not occurrences:
        return
    machine = store.machine_id(state)
    session = store.session_token(state, agent, payload.get("session_id", ""))
    today = date.today().isoformat()
    for kind, name, invoked_by in occurrences:
        event = store.Event(today, machine, agent, session, kind, name, invoked_by)
        store.append(state, event)


def deduplicated(
    agent: str, payload: dict, occurrences: list[agents.Occurrence], state: Path
) -> list[agents.Occurrence]:
    pending = store.Pending(state)
    session_key = store.session_key(payload.get("session_id", ""))
    if agents.is_prompt(agent, payload):
        pending.remember(session_key, [name for _, name, _ in occurrences])
        return occurrences
    return [
        (kind, name, invoked_by)
        for kind, name, invoked_by in occurrences
        if not (invoked_by == "model" and pending.consume(session_key, name))
    ]
