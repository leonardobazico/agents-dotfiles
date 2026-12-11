from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable

from cli_arguments import parse_arguments


def report_usage_error(cli: str, message: str) -> int:
    print(f"{cli}.py: {message}", file=sys.stderr)
    return 2


def launch_failure_status(error: OSError) -> int:
    return 127 if isinstance(error, FileNotFoundError) else 126


def exit_status(returncode: int) -> int:
    return 128 - returncode if returncode < 0 else returncode


def run_cli(
    command: list[str],
    cwd: str | None = None,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
) -> int:
    stdin = (
        {"input": stdin_text}
        if stdin_text is not None
        else {"stdin": subprocess.DEVNULL}
    )
    cli = command[0]
    try:
        completed = subprocess.run(
            command, cwd=cwd, env=env, text=True, check=False, **stdin
        )
    except OSError as error:
        print(f"{cli}.py: could not run {cli}: {error}", file=sys.stderr)
        return launch_failure_status(error)
    return exit_status(completed.returncode)


ReviewRunner = Callable[[str, list[str]], int]
DirectoryValidator = Callable[[list[str]], "str | None"]


def accept_any_directories(_add_dirs: list[str]) -> str | None:
    return None


def run_from_stdin(
    arguments: list[str],
    cli: str,
    run_review: ReviewRunner,
    find_directory_error: DirectoryValidator = accept_any_directories,
) -> int:
    description = f"Run {cli} as a read-only reviewer with a prompt from stdin."
    options = parse_arguments(arguments, description)
    directory_error = find_directory_error(options.add_dir)
    if directory_error:
        return report_usage_error(cli, directory_error)
    prompt = sys.stdin.read()
    if not prompt.strip():
        return report_usage_error(cli, "empty prompt on stdin")
    return run_review(prompt, options.add_dir)
