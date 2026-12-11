import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

INCLUDE_KEY_PATTERN = r"^include(if\..*)?\.path$"


@dataclass
class _TraversalState:
    home: Path
    default_paths: set[Path]
    stderr: TextIO
    visited: set[tuple[Path, Path]] = field(default_factory=set)
    recorded_set: set[Path] = field(default_factory=set)
    recorded: list[Path] = field(default_factory=list)


def _check_config_target(path: Path, stderr: TextIO) -> bool:
    if path.is_symlink() and not path.exists():
        print(f"warning: skipping broken symlink: {path}", file=stderr)
        return False
    if not path.exists():
        return False
    if path.is_dir():
        print(f"warning: skipping directory include target: {path}", file=stderr)
        return False
    return True


def _parse_git_config_output(stdout: str, opened_dir: Path) -> list[Path]:
    paths: list[Path] = []
    for entry in stdout.split("\0"):
        if not entry or "\n" not in entry:
            continue
        _, raw_value = entry.split("\n", 1)
        if not raw_value:
            continue
        candidate = Path(raw_value)
        paths.append(candidate if candidate.is_absolute() else opened_dir / candidate)
    return paths


def _read_include_paths(
    config_path: Path, home: Path, stderr: TextIO
) -> list[Path] | None:
    env = {
        **os.environ,
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
    }
    completed = subprocess.run(
        [
            "git",
            "config",
            "--file",
            str(config_path),
            "--no-includes",
            "--type=path",
            "--null",
            "--get-regexp",
            INCLUDE_KEY_PATTERN,
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    if completed.returncode == 1 and not completed.stderr:
        return []
    if completed.returncode != 0:
        msg = completed.stderr.strip() or f"exit {completed.returncode}"
        print(f"warning: skipping unreadable config {config_path}: {msg}", file=stderr)
        return None
    return _parse_git_config_output(completed.stdout, config_path.parent)


def _record_path(resolved: Path, state: _TraversalState) -> None:
    if resolved in state.default_paths or resolved in state.recorded_set:
        return
    state.recorded_set.add(resolved)
    state.recorded.append(resolved)


def _visit_config(path: Path, state: _TraversalState) -> None:
    if not _check_config_target(path, state.stderr):
        return
    resolved = path.resolve()
    visit_key = (resolved, path.parent)
    if visit_key in state.visited:
        return
    state.visited.add(visit_key)
    includes = _read_include_paths(path, state.home, state.stderr)
    if includes is None:
        return
    _record_path(resolved, state)
    for include_path in includes:
        _visit_config(include_path, state)


def collect_git_config_paths(
    home: Path,
    xdg_config_home: Path | None = None,
    stderr: TextIO = sys.stderr,
) -> list[Path]:
    xdg_base = xdg_config_home if xdg_config_home is not None else home / ".config"
    top_level = [home / ".gitconfig", xdg_base / "git" / "config"]
    default_paths = {
        home.resolve() / ".gitconfig",
        home.resolve() / ".config" / "git" / "config",
    }
    state = _TraversalState(home=home, default_paths=default_paths, stderr=stderr)
    for config_path in top_level:
        _visit_config(config_path, state)
    return state.recorded
