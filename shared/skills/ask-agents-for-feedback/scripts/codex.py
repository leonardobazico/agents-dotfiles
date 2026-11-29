#!/usr/bin/env python3
"""Run Codex in read-only mode with a prompt from stdin."""

import sys

from cli_arguments import append_directories
from cli_runner import run_cli, run_from_stdin

READONLY_SANDBOX = ["--sandbox", "read-only"]
REJECT_UNKNOWN_CONFIG_KEYS = ["--strict-config"]
IGNORE_CONFIG_THAT_WIDENS_SANDBOX = ["--ignore-user-config", "--ignore-rules"]
WITHOUT_APP_OR_PLUGIN_MCP_TOOLS = ["--disable", "apps", "--disable", "plugins"]
NEVER_ESCALATE = ["-c", 'approval_policy="never"']
ISOLATED_READONLY_EXEC = [
    "exec",
    *READONLY_SANDBOX,
    *REJECT_UNKNOWN_CONFIG_KEYS,
    *IGNORE_CONFIG_THAT_WIDENS_SANDBOX,
    *WITHOUT_APP_OR_PLUGIN_MCP_TOOLS,
    *NEVER_ESCALATE,
]


def build_command(add_dirs: list[str]) -> list[str]:
    return append_directories(["codex", *ISOLATED_READONLY_EXEC], add_dirs)


def run_review(prompt: str, add_dirs: list[str]) -> int:
    return run_cli(build_command(add_dirs), stdin_text=prompt)


if __name__ == "__main__":
    raise SystemExit(run_from_stdin(sys.argv[1:], "codex", run_review))
