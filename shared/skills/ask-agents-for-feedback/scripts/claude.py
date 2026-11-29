#!/usr/bin/env python3
"""Run Claude restricted to file reads and git history, with a prompt from stdin."""

import sys

from cli_arguments import append_directories
from cli_runner import run_cli, run_from_stdin

WITHOUT_SETTINGS_FILES_OR_MCP = ["--restricted", "--strict-mcp-config"]
DENY_UNLISTED_TOOL_CALLS = ["--permission-mode", "dontAsk"]
FILE_AND_SHELL_TOOLS = ["--tools", "Read,Grep,Glob,Bash"]
GIT_READ_COMMANDS = [
    "--allowedTools",
    "Bash(git log:*)",
    "Bash(git show:*)",
    "Bash(git diff:*)",
    "Bash(git blame:*)",
    "Bash(git status:*)",
]
DENY_GIT_FILE_OUTPUT = ["--disallowedTools", "Bash(git * --output*)"]
ISOLATED_READONLY_FLAGS = [
    *WITHOUT_SETTINGS_FILES_OR_MCP,
    *DENY_UNLISTED_TOOL_CALLS,
    *FILE_AND_SHELL_TOOLS,
    *GIT_READ_COMMANDS,
    *DENY_GIT_FILE_OUTPUT,
]


def build_command(add_dirs: list[str]) -> list[str]:
    command = append_directories(["claude", *ISOLATED_READONLY_FLAGS], add_dirs)
    return [*command, "--print"]


def run_review(prompt: str, add_dirs: list[str]) -> int:
    return run_cli(build_command(add_dirs), stdin_text=prompt)


if __name__ == "__main__":
    raise SystemExit(run_from_stdin(sys.argv[1:], "claude", run_review))
