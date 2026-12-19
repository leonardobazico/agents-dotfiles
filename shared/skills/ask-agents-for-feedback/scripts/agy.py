#!/usr/bin/env python3
"""Run Antigravity (`agy`) in read-only print mode using a prompt from stdin."""

import json
import os
import sys

from cli_arguments import append_directories
from cli_runner import run_cli, run_from_stdin
from mutating_commands import MUTATING_GIT_SUBCOMMANDS, MUTATING_SHELL_COMMANDS


# Headless mode cannot prompt, so an unlisted read is auto-denied and the review
# produces no output.
def build_read_only_settings() -> str:
    git_commands = [f"git {name}" for name in MUTATING_GIT_SUBCOMMANDS]
    commands = [*MUTATING_SHELL_COMMANDS, *git_commands]
    deny = ["write_file(*)", *(f"command({name})" for name in commands)]
    return json.dumps({"permissions": {"allow": ["read_file(*)"], "deny": deny}})


# agy's terminal cannot read a gitconfig symlinked outside the workspace.
def build_environment_without_global_gitconfig() -> dict[str, str]:
    return {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null"}


def build_command(prompt: str, add_dirs: list[str]) -> list[str]:
    command = [
        "agy",
        "--settings",
        build_read_only_settings(),
        "--disable-slash-commands",
    ]
    append_directories(command, add_dirs)
    return [*command, "--print", prompt]


def run_review(prompt: str, add_dirs: list[str]) -> int:
    return run_cli(
        build_command(prompt.rstrip("\r\n"), add_dirs),
        env=build_environment_without_global_gitconfig(),
    )


if __name__ == "__main__":
    raise SystemExit(run_from_stdin(sys.argv[1:], "agy", run_review))
