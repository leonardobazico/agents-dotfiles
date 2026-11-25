#!/usr/bin/env python3
"""Read commit, range, or topic evidence from the current Git repository."""

from __future__ import annotations

import argparse
import subprocess
import sys


class GitCommandError(Exception):
    pass


def run_git(arguments: list[str]) -> str:
    try:
        result = subprocess.run(
            ["git", *arguments],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except OSError as error:
        raise GitCommandError(f"could not run git: {error}") from error

    if result.returncode != 0:
        message = result.stderr.strip() or "git command failed"
        raise GitCommandError(message)
    return result.stdout


def inspect_scope(scope: str) -> str:
    if scope.startswith("-"):
        raise GitCommandError("scope must be a commit or revision range, not an option")

    if ".." in scope:
        try:
            validated_scope = run_git(["rev-list", "--max-count=1", scope])
        except GitCommandError as error:
            raise GitCommandError(
                f"invalid revision range '{scope}': {error}"
            ) from error
        if not validated_scope.strip():
            raise GitCommandError(f"no commits found in scope: {scope}")
        return run_git(
            [
                "log",
                "--no-ext-diff",
                "--no-renames",
                "--format=fuller",
                "--stat",
                "--patch",
                scope,
            ]
        )

    try:
        commit = run_git(["rev-parse", "--verify", "--quiet", f"{scope}^{{commit}}"])
    except GitCommandError as error:
        raise GitCommandError(f"invalid commit scope '{scope}': {error}") from error
    return run_git(
        [
            "show",
            "--no-ext-diff",
            "--no-renames",
            "--format=fuller",
            "--stat",
            "--patch",
            commit.strip(),
        ]
    )


def search_history(terms: list[str]) -> str:
    if not any(term.strip() for term in terms):
        raise GitCommandError("search terms cannot be empty")

    grep_options = [f"--grep={term}" for term in terms]
    results = run_git(
        [
            "log",
            "--all",
            "--regexp-ignore-case",
            "--all-match",
            "--max-count=20",
            *grep_options,
            "--format=fuller",
            "--stat",
        ]
    )
    return results or f"No commits matched: {' '.join(terms)}\n"


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--scope", help="commit reference or Git revision range")
    scope.add_argument(
        "--search",
        nargs="+",
        help="case-insensitive terms that must all appear in a commit message",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    try:
        options = parse_arguments(arguments)
        output = (
            inspect_scope(options.scope)
            if options.scope
            else search_history(options.search)
        )
    except GitCommandError as error:
        print(f"inspect_git_history: {error}", file=sys.stderr)
        return 2

    print(output, end="" if output.endswith("\n") else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
