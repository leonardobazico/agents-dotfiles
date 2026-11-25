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


def show_changes(command: str, revision: str, include_patch: bool) -> str:
    patch_options = ["--patch"] if include_patch else []
    return run_git(
        [
            command,
            "--no-ext-diff",
            "--no-renames",
            "--format=fuller",
            "--stat",
            *patch_options,
            revision,
        ]
    )


def inspect_range(scope: str, include_patch: bool) -> str:
    try:
        validated_scope = run_git(["rev-list", "--max-count=1", scope])
    except GitCommandError as error:
        raise GitCommandError(f"invalid revision range '{scope}': {error}") from error
    if not validated_scope.strip():
        raise GitCommandError(f"no commits found in scope: {scope}")
    return show_changes("log", scope, include_patch)


def inspect_commit(scope: str) -> str:
    try:
        commit = run_git(["rev-parse", "--verify", "--quiet", f"{scope}^{{commit}}"])
    except GitCommandError as error:
        raise GitCommandError(f"'{scope}' is not a commit") from error
    return show_changes("show", commit.strip(), include_patch=True)


def inspect_scope(scope: str, include_patch: bool) -> str:
    if scope.startswith("-"):
        raise GitCommandError("scope must be a commit or revision range, not an option")
    if ".." in scope:
        return inspect_range(scope, include_patch)
    return inspect_commit(scope)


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
    parser.add_argument(
        "--patch",
        action="store_true",
        help="include patches for a revision range (single commits always do)",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    try:
        options = parse_arguments(arguments)
        output = (
            inspect_scope(options.scope, options.patch)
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
