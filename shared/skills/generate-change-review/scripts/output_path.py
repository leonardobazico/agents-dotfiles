from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from git_exec import run_git

IGNORED_DIR_CANDIDATES = (".scratches", ".scratch", ".tmp")


class UnignoredOutputError(RuntimeError):
    pass


def build_slug(raw: str) -> str:
    text = raw.replace("...", "-to-").replace("..", "-to-")
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-.")
    return text or "changes"


def _git_path_matches(repo: Path, path: Path, *args: str) -> bool:
    repo_root = repo.resolve()
    candidate = path.resolve()
    if not candidate.is_relative_to(repo_root):
        return False
    rel = str(candidate.relative_to(repo_root))
    return run_git(repo_root, *args, rel, check=False).returncode == 0


def is_tracked_by_git(repo: Path, path: Path) -> bool:
    return _git_path_matches(repo, path, "ls-files", "--error-unmatch", "--")


def is_git_ignored(repo: Path, path: Path) -> bool:
    return _git_path_matches(repo, path, "check-ignore", "-q", "--no-index")


def _assert_safe_destination(repo: Path, candidate: Path, allow_tracked: bool) -> None:
    if candidate.is_symlink():
        raise UnignoredOutputError(f"Refused symlink output path: {candidate}")
    resolved = candidate.resolve()
    if allow_tracked or not resolved.is_relative_to(repo):
        return
    if is_tracked_by_git(repo, resolved):
        raise UnignoredOutputError(
            f"Refused tracked file inside git repository: {resolved}"
        )
    if not is_git_ignored(repo, resolved):
        raise UnignoredOutputError(
            f"Refused output path inside git worktree that is not gitignored: "
            f"{resolved}. Pick an ignored folder or a path outside the repo."
        )


def resolve_output_path(
    repo: Path,
    slug: str,
    explicit: Path | None = None,
    *,
    allow_tracked: bool = False,
    temp_root: Path | None = None,
) -> Path:
    repo = repo.resolve()
    if explicit is not None:
        candidate = explicit if explicit.is_absolute() else repo / explicit
        _assert_safe_destination(repo, candidate, allow_tracked)
        return candidate.resolve()

    filename = f"{build_slug(slug)}-review.html"
    for dirname in IGNORED_DIR_CANDIDATES:
        folder = repo / dirname
        probe = folder / filename
        if (
            folder.is_dir()
            and is_git_ignored(repo, probe)
            and not is_tracked_by_git(repo, probe)
        ):
            _assert_safe_destination(repo, probe, allow_tracked=False)
            return probe.resolve()

    base_tmp = (temp_root or Path(tempfile.gettempdir())).resolve()
    uid = os.getuid() if hasattr(os, "getuid") else 0
    candidate = base_tmp / f"change-reviews-{uid}" / build_slug(repo.name) / filename
    _assert_safe_destination(repo, candidate, allow_tracked=False)
    return candidate


def write_output_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise UnignoredOutputError(f"Refused symlink output path: {path}")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
