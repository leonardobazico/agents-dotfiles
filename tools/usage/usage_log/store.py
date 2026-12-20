import copy
import fcntl
import hashlib
import json
import os
import secrets
import tempfile
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import astuple, dataclass
from datetime import date
from pathlib import Path

STATE_SUBDIRECTORY = "agents-dotfiles"
LOG_FILE = "usage.tsv"
MACHINE_ID_FILE = "machine-id"
SESSION_TOKENS_FILE = "session-tokens.json"
PENDING_PROMPT_FILE = "pending-prompt.json"
LAST_PROMPT_FILE = "last-prompt.json"
RECENT_SESSION_LIMIT = 32
PRIVATE_DIRECTORY_MODE = 0o700
PRIVATE_FILE_MODE = 0o600


@dataclass(frozen=True)
class Event:
    date: str
    machine: str
    agent: str
    session: str
    kind: str
    name: str
    invoked_by: str


def state_dir(environ: Mapping[str, str]) -> Path:
    xdg_state_home = environ.get("XDG_STATE_HOME", "")
    if os.path.isabs(xdg_state_home):
        return Path(xdg_state_home) / STATE_SUBDIRECTORY
    return Path(environ["HOME"]) / ".local" / "state" / STATE_SUBDIRECTORY


def machine_id(state: Path) -> str:
    path = state / MACHINE_ID_FILE
    with exclusive_lock(state):
        if not path.exists():
            replace_private_file(path, f"{uuid.uuid4()}\n")
    return path.read_text().strip()


def session_token(state: Path, agent: str, agent_session_id: str) -> str:
    if not agent_session_id:
        return ""
    key = hashlib.sha256(f"{agent}:{agent_session_id}".encode()).hexdigest()
    with editing_json(state / SESSION_TOKENS_FILE) as tokens:
        token = tokens.get(key, {}).get("token") or secrets.token_hex(8)
        tokens[key] = {"token": token, "last_seen": date.today().isoformat()}
    return token


def session_key(agent_session_id: str) -> str:
    return hashlib.sha256(agent_session_id.encode()).hexdigest()


@dataclass(frozen=True)
class Pending:
    state: Path

    def remember(self, session_key: str, names: list[str]) -> None:
        with editing_json(self.state / PENDING_PROMPT_FILE) as pending:
            pending.pop(session_key, None)
            if names:
                pending[session_key] = names
            keep_recent_sessions(pending)

    def consume(self, session_key: str, name: str) -> bool:
        with editing_json(self.state / PENDING_PROMPT_FILE) as pending:
            names = pending.get(session_key, [])
            if name not in names:
                return False
            names.remove(name)
            if not names:
                del pending[session_key]
            return True


@dataclass(frozen=True)
class LastPrompts:
    state: Path

    def replace(self, session_key: str, prompt: str) -> bool:
        digest = hashlib.sha256(f"{session_key}:{prompt}".encode()).hexdigest()
        with editing_json(self.state / LAST_PROMPT_FILE) as last_prompts:
            if last_prompts.get(session_key) == digest:
                return False
            last_prompts.pop(session_key, None)
            last_prompts[session_key] = digest
            keep_recent_sessions(last_prompts)
            return True


def keep_recent_sessions(by_session: dict) -> None:
    for stale in list(by_session)[:-RECENT_SESSION_LIMIT]:
        del by_session[stale]


@contextmanager
def editing_json(path: Path) -> Iterator[dict]:
    with exclusive_lock(path.parent):
        content = read_json_object(path)
        unchanged = copy.deepcopy(content)
        yield content
        if content != unchanged:
            replace_private_file(path, json.dumps(content, indent=2) + "\n")


def read_json_object(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def append(state: Path, event: Event) -> None:
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT
    with exclusive_lock(state):
        descriptor = os.open(state / LOG_FILE, flags, PRIVATE_FILE_MODE)
        try:
            os.fchmod(descriptor, PRIVATE_FILE_MODE)
            os.write(descriptor, log_line(event).encode())
        finally:
            os.close(descriptor)


def log_line(event: Event) -> str:
    return "\t".join(astuple(event)) + "\n"


def keep_events_after(state: Path, day: str) -> None:
    with exclusive_lock(state):
        kept = [event for event in read_events(state) if event.date > day]
        replace_private_file(state / LOG_FILE, "".join(map(log_line, kept)))


def forget_sessions_last_seen_by(state: Path, day: str) -> None:
    with editing_json(state / SESSION_TOKENS_FILE) as tokens:
        for key in [key for key, seen in tokens.items() if seen["last_seen"] <= day]:
            del tokens[key]


def read_events(state: Path) -> list[Event]:
    log = state / LOG_FILE
    if not log.exists():
        return []
    return [Event(*line.split("\t")) for line in log.read_text().splitlines()]


def make_private_dir(state: Path) -> None:
    state.mkdir(mode=PRIVATE_DIRECTORY_MODE, parents=True, exist_ok=True)
    os.chmod(state, PRIVATE_DIRECTORY_MODE)


@contextmanager
def exclusive_lock(state: Path) -> Iterator[None]:
    make_private_dir(state)
    descriptor = os.open(state, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def replace_private_file(path: Path, content: str) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(descriptor, "w") as temporary_file:
        temporary_file.write(content)
    os.replace(temporary, path)
