#!/usr/bin/env python3
"""Run Copilot limited to reads and read-only shell with a prompt from stdin."""

import json
import os
import sys
from pathlib import Path

from cli_arguments import append_directories
from cli_runner import run_cli, run_from_stdin
from mutating_commands import MUTATING_GIT_SUBCOMMANDS


def build_command(
    prompt: str, add_dirs: list[str], saved_commands: list[str]
) -> list[str]:
    command = [
        "copilot",
        "--prompt",
        prompt,
        "--model",
        "gpt-6-luna",
        "--available-tools=grep,glob,view,bash",
        "--disable-builtin-mcps",
        "--deny-tool=write",
        *deny_shell_rules(MUTATING_GIT_SUBCOMMANDS, saved_commands),
    ]
    append_directories(command, add_dirs)
    return [*command, "--silent"]


def deny_shell_rules(git_subcommands: list[str], commands: list[str]) -> list[str]:
    shell_commands = [f"git {name}" for name in git_subcommands] + commands
    return [f"--deny-tool=shell({name})" for name in shell_commands]


def read_saved_commands(copilot_home: Path) -> list[str]:
    config_file = copilot_home / "permissions-config.json"
    if not config_file.exists():
        return []
    config = json.loads(config_file.read_text(encoding="utf-8"))
    return [
        identifier
        for location in config.get("locations", {}).values()
        for approval in location.get("tool_approvals", [])
        for identifier in approval.get("commandIdentifiers", [])
    ]


def find_copilot_home() -> Path:
    return Path(os.environ.get("COPILOT_HOME", Path.home() / ".copilot"))


def run_review(prompt: str, add_dirs: list[str]) -> int:
    saved_commands = read_saved_commands(find_copilot_home())
    return run_cli(build_command(prompt.rstrip("\r\n"), add_dirs, saved_commands))


if __name__ == "__main__":
    raise SystemExit(run_from_stdin(sys.argv[1:], "copilot", run_review))
