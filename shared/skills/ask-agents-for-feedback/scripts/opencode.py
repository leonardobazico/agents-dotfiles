#!/usr/bin/env python3
"""Run an OpenCode review agent limited to reads and git history."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from cli_runner import report_usage_error, run_cli, run_from_stdin

GIT_READ_COMMANDS = ["git log", "git show", "git diff", "git blame", "git status"]
COMMAND_PREFIXES_BEFORE_AND_AFTER_RTK_REWRITE = ["", "rtk "]
REJECTED_WHEN_NON_INTERACTIVE = "ask"
GIT_FILE_OUTPUT = "* --output*"


def build_shell_permissions() -> dict[str, str]:
    permissions = {"*": REJECTED_WHEN_NON_INTERACTIVE}
    for prefix in COMMAND_PREFIXES_BEFORE_AND_AFTER_RTK_REWRITE:
        for command in GIT_READ_COMMANDS:
            permissions[f"{prefix}{command}"] = "allow"
            permissions[f"{prefix}{command} *"] = "allow"
    permissions[GIT_FILE_OUTPUT] = "deny"
    return permissions


def build_review_agent_config() -> str:
    permission = {
        "*": REJECTED_WHEN_NON_INTERACTIVE,
        "read": "allow",
        "grep": "allow",
        "glob": "allow",
        "list": "allow",
        "shell": build_shell_permissions(),
    }
    agent = {"mode": "primary", "permission": permission}
    return json.dumps({"agent": {"review": agent}})


def build_environment() -> dict[str, str]:
    # The background service ignores this environment; --standalone does not.
    return {
        **os.environ,
        "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
        "OPENCODE_CONFIG_CONTENT": build_review_agent_config(),
    }


def build_command(prompt: str) -> list[str]:
    return [
        "opencode",
        "run",
        "--standalone",
        "--model",
        "github-copilot/gpt-6-luna",
        "--agent",
        "review",
        "--",
        prompt,
    ]


def find_workspace_error(add_dirs: list[str]) -> str | None:
    if len(add_dirs) > 1:
        return "accepts at most one --add-dir workspace"
    if add_dirs and not Path(add_dirs[0]).is_dir():
        return f"workspace is not a directory: {add_dirs[0]}"
    return None


def run_review(prompt: str, add_dirs: list[str]) -> int:
    workspace_error = find_workspace_error(add_dirs)
    if workspace_error:
        return report_usage_error("opencode", workspace_error)
    return run_cli(
        build_command(prompt.rstrip("\r\n")),
        cwd=add_dirs[0] if add_dirs else None,
        env=build_environment(),
    )


if __name__ == "__main__":
    raise SystemExit(
        run_from_stdin(sys.argv[1:], "opencode", run_review, find_workspace_error)
    )
