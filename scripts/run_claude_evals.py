#!/usr/bin/env python3
"""Run a skill's eval cases under `claude plugin eval` with this repo's pinned flags.

Flags not listed here pass through to `claude plugin eval` unchanged.
"""

import argparse
import os
import subprocess
import sys

PINNED_FLAGS = ["--no-publish", "--allow-tools", "Bash", "--scaffold"]
DEFAULT_MODEL = "sonnet"
CREDENTIAL_LIMIT = (
    "claude plugin eval refuses the Bash grant while ~/.aws/config holds a"
    " credential_process or credential_source entry; move that profile aside"
    " for the run."
)
USAGE_LOGGING_OFF = {"AGENTS_DOTFILES_USAGE_OFF": "1"}


class EvalCommand:
    @classmethod
    def create(cls):
        environment = {**os.environ, **USAGE_LOGGING_OFF}
        return cls(lambda command: subprocess.run(command, env=environment).returncode)

    @classmethod
    def create_null(cls, exit_code: int = 0):
        return cls(lambda _command: exit_code)

    def __init__(self, run):
        self._run = run
        self.commands: list[list[str]] = []

    def run(self, command: list[str]) -> int:
        self.commands.append(command)
        return self._run(command)

    def track_commands(self) -> list[list[str]]:
        return self.commands


def parse_arguments(arguments: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(
        description=__doc__, epilog=CREDENTIAL_LIMIT, allow_abbrev=False
    )
    parser.add_argument("skill_dir")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    for flag in ("--case", "--runs", "--threshold"):
        parser.add_argument(flag)
    parser.add_argument("--json", nargs="?", const="")
    return parser.parse_known_args(arguments)


def build_command(options: argparse.Namespace, passthrough: list[str]) -> list[str]:
    command = ["claude", "plugin", "eval", options.skill_dir, *PINNED_FLAGS]
    command += ["--model", options.model]
    for flag in ("case", "runs", "threshold"):
        value = getattr(options, flag)
        if value is not None:
            command += [f"--{flag}", value]
    if options.json is not None:
        command += ["--json", *([options.json] if options.json else [])]
    return command + passthrough


def main(arguments: list[str], eval_command: EvalCommand | None = None) -> int:
    options, passthrough = parse_arguments(arguments)
    eval_command = eval_command or EvalCommand.create()
    return eval_command.run(build_command(options, passthrough))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
