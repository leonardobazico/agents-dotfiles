from __future__ import annotations

import argparse
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

GIT_REPO_ENV_VARS = {
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_PREFIX",
}
DIFF_FLAGS = (
    "-M",
    "-U3",
    "--src-prefix=a/",
    "--dst-prefix=b/",
    "--no-ext-diff",
    "--no-color",
)


class InvalidTargetError(ValueError):
    pass


@dataclass(frozen=True)
class TargetSpec:
    mode: str
    rev: str | None = None
    paths: tuple[str, ...] = ()


def clean_git_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in GIT_REPO_ENV_VARS}


def run_git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=repo,
        env=clean_git_env(),
        capture_output=True,
        text=True,
        check=check,
    )


def read_head_ref(repo: Path) -> str | None:
    proc = run_git(repo, "rev-parse", "--short", "HEAD", check=False)
    return proc.stdout.strip() if proc.returncode == 0 else None


def empty_tree_hash(repo: Path) -> str:
    return run_git(repo, "hash-object", "-t", "tree", "/dev/null").stdout.strip()


def validate_rev_token(token: str, label: str) -> str:
    cleaned = token.strip()
    if not cleaned or cleaned.startswith("-"):
        raise InvalidTargetError(f"Invalid {label}: {token!r}")
    return cleaned


def verify_revision(repo: Path, rev: str) -> None:
    validate_rev_token(rev, "revision")
    proc = run_git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}", check=False)
    if proc.returncode != 0:
        detail = proc.stderr.strip() or f"unknown revision {rev!r}"
        raise InvalidTargetError(detail)


def validate_range(repo: Path, raw_range: str) -> tuple[str, bool]:
    rev = validate_rev_token(raw_range, "range")
    if "..." in rev:
        left, right = rev.split("...", 1)
        is_triple = True
    elif ".." in rev:
        left, right = rev.split("..", 1)
        is_triple = False
    else:
        raise InvalidTargetError(f"Range must contain '..' or '...': {rev!r}")
    verify_revision(repo, left)
    verify_revision(repo, right)
    return rev, is_triple


def add_target_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", default=".", help="Path to git repository root")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--range", dest="rev_range", help="Git range, e.g. base..HEAD")
    group.add_argument("--commit", help="Single commit revision")
    group.add_argument("--staged", action="store_true", help="Staged index changes")
    group.add_argument(
        "--uncommitted", action="store_true", help="Staged, unstaged, and untracked"
    )
    parser.add_argument("--files", nargs="*", default=(), help="Optional path filter")


def target_from_args(args: argparse.Namespace) -> TargetSpec:
    paths = tuple(args.files or ())
    if args.rev_range:
        return TargetSpec(mode="range", rev=args.rev_range, paths=paths)
    if args.commit:
        return TargetSpec(mode="commit", rev=args.commit, paths=paths)
    if args.staged:
        return TargetSpec(mode="staged", paths=paths)
    return TargetSpec(mode="uncommitted", paths=paths)
