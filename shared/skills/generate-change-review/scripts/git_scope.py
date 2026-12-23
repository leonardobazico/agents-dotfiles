from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from git_diff_parser import (
    CommitInfo,
    FileDiff,
    parse_commit_log,
    parse_name_status_z,
    parse_unified_diff,
    parse_untracked_diff,
)
from git_exec import (
    DIFF_FLAGS,
    empty_tree_hash,
    read_head_ref,
    run_git,
    validate_range,
    validate_rev_token,
    verify_revision,
)
from git_exec import InvalidTargetError as InvalidTargetError
from git_exec import TargetSpec as TargetSpec
from git_exec import add_target_arguments as add_target_arguments
from git_exec import target_from_args as target_from_args


class EmptyDiffError(RuntimeError):
    pass


@dataclass(frozen=True)
class ChangeSet:
    repo_name: str
    target_label: str
    slug_source: str
    head_ref: str
    snapshot_id: str
    commits: tuple[CommitInfo, ...]
    files: tuple[FileDiff, ...]
    zero_net_diff_paths: tuple[str, ...]

    def summary_meta(self) -> dict[str, object]:
        return {
            "repoName": self.repo_name,
            "targetLabel": self.target_label,
            "head": self.head_ref,
            "snapshotId": self.snapshot_id,
            "commitCount": len(self.commits),
            "filesChanged": len(self.files),
            "insertions": sum(f.add for f in self.files),
            "deletions": sum(f.del_count for f in self.files),
            "zeroNetDiffPaths": list(self.zero_net_diff_paths),
        }


@dataclass(frozen=True)
class _ScopeQuery:
    repo: Path
    target: TargetSpec
    tail: list[str]
    base: str


@dataclass(frozen=True)
class _RawChanges:
    commits: tuple[CommitInfo, ...]
    files: list[FileDiff]
    label: str
    slug: str


def _read_commits(repo: Path, rev_args: list[str]) -> tuple[CommitInfo, ...]:
    fmt = "--format=%H%x1f%h%x1f%ad%x1f%s%x1f%b%x1e"
    meta = run_git(repo, "log", "--reverse", "--date=short", fmt, *rev_args).stdout
    numstat_args = (
        "log",
        "--reverse",
        "--no-renames",
        "--numstat",
        "-z",
        "--format=@@@%h",
    )
    stats = run_git(repo, *numstat_args, *rev_args).stdout
    return parse_commit_log(meta, stats)


def _diff_files(
    repo: Path, git_cmd: list[str], display_cmd: list[str], tail: list[str]
) -> list[FileDiff]:
    ns_raw = run_git(repo, *git_cmd, "--name-status", "-z", "-M", *tail).stdout
    statuses = parse_name_status_z(ns_raw)
    if not statuses:
        return []
    patch_raw = run_git(repo, *git_cmd, *DIFF_FLAGS, *tail).stdout
    return parse_unified_diff(patch_raw, statuses, display_cmd)


def _collect_untracked(repo: Path, paths: tuple[str, ...]) -> list[FileDiff]:
    args = ["ls-files", "--others", "--exclude-standard", "-z"]
    if paths:
        args.extend(["--", *paths])
    raw = run_git(repo, *args).stdout
    result: list[FileDiff] = []
    for rel in (p for p in raw.split("\0") if p):
        cmd = ("diff", "--no-index", *DIFF_FLAGS[1:], "--", "/dev/null", rel)
        proc = run_git(repo, *cmd, check=False)
        if proc.returncode not in (0, 1):
            raise RuntimeError(proc.stderr.strip() or f"diff failed for {rel}")
        result.append(parse_untracked_diff(rel, proc.stdout))
    return result


def _collect_range(q: _ScopeQuery) -> _RawChanges:
    rev, is_triple = validate_range(q.repo, q.target.rev or "")
    log_args = (["--right-only", rev] if is_triple else [rev]) + q.tail
    commits = _read_commits(q.repo, log_args)
    files = _diff_files(q.repo, ["diff", rev], ["git", "diff", rev], q.tail)
    return _RawChanges(commits, files, rev, rev)


def _collect_commit(q: _ScopeQuery) -> _RawChanges:
    rev = validate_rev_token(q.target.rev or "", "commit")
    verify_revision(q.repo, rev)
    commits = _read_commits(q.repo, ["-1", "--first-parent", "-m", rev, *q.tail])
    parent = run_git(q.repo, "rev-parse", "--verify", f"{rev}^1", check=False)
    base = parent.stdout.strip() if parent.returncode == 0 else empty_tree_hash(q.repo)
    files = _diff_files(q.repo, ["diff", base, rev], ["git", "show", rev], q.tail)
    short = commits[0].short_hash if commits else rev
    return _RawChanges(commits, files, f"commit {short}", f"commit-{short}")


def _collect_staged(q: _ScopeQuery) -> _RawChanges:
    files = _diff_files(
        q.repo, ["diff", "--cached", q.base], ["git", "diff", "--cached"], q.tail
    )
    return _RawChanges((), files, "staged changes", "staged")


def _collect_uncommitted(q: _ScopeQuery) -> _RawChanges:
    tracked = _diff_files(q.repo, ["diff", q.base], ["git", "diff", q.base], q.tail)
    by_path = {f.path: f for f in tracked}
    for untracked in _collect_untracked(q.repo, q.target.paths):
        by_path[untracked.path] = untracked
    return _RawChanges((), list(by_path.values()), "uncommitted changes", "uncommitted")


MODE_COLLECTORS = {
    "range": _collect_range,
    "commit": _collect_commit,
    "staged": _collect_staged,
    "uncommitted": _collect_uncommitted,
}


def _compute_snapshot_id(label: str, files: list[FileDiff]) -> str:
    payload = [
        {"p": f.path, "s": f.state, "a": f.add, "d": f.del_count, "l": list(f.lines)}
        for f in files
    ]
    raw = json.dumps({"label": label, "files": payload}, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:12]


def collect_changes(repo: Path, target: TargetSpec) -> ChangeSet:
    collector = MODE_COLLECTORS.get(target.mode)
    if collector is None:
        raise InvalidTargetError(f"Unsupported mode: {target.mode}")
    repo = repo.resolve()
    tail = ["--", *target.paths] if target.paths else []
    head_short = read_head_ref(repo)
    base = "HEAD" if head_short is not None else empty_tree_hash(repo)
    raw = collector(_ScopeQuery(repo=repo, target=target, tail=tail, base=base))
    if not raw.files:
        raise EmptyDiffError(f"No changed files found for {raw.label}.")

    raw.files.sort(key=lambda f: f.path)
    net_paths = {f.path for f in raw.files}
    touched = {p for c in raw.commits for p in c.paths}
    return ChangeSet(
        repo_name=repo.name,
        target_label=raw.label,
        slug_source=raw.slug,
        head_ref=head_short or "unborn",
        snapshot_id=_compute_snapshot_id(raw.label, raw.files),
        commits=raw.commits,
        files=tuple(raw.files),
        zero_net_diff_paths=tuple(sorted(touched - net_paths)),
    )
