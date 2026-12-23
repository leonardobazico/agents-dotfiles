from __future__ import annotations

import re
import shlex
from dataclasses import dataclass

from file_roles import infer_role

MAX_DIFF_LINES = 800


@dataclass(frozen=True)
class CommitInfo:
    full_hash: str
    short_hash: str
    date: str
    subject: str
    body: str
    insertions: int
    deletions: int
    paths: tuple[str, ...]


@dataclass(frozen=True)
class FileDiff:
    path: str
    role: str
    state: str
    add: int
    del_count: int
    diff_cmd: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class NameStatus:
    code: str
    old_path: str
    new_path: str


def parse_name_status_z(raw: str) -> list[NameStatus]:
    tokens = [t for t in raw.split("\0") if t]
    entries: list[NameStatus] = []
    idx = 0
    while idx < len(tokens):
        code = tokens[idx]
        idx += 1
        if code.startswith(("R", "C")):
            old_p, new_p = tokens[idx], tokens[idx + 1]
            idx += 2
            entries.append(NameStatus(code=code[0], old_path=old_p, new_path=new_p))
        else:
            p = tokens[idx]
            idx += 1
            entries.append(NameStatus(code=code[0], old_path=p, new_path=p))
    return entries


def _cap_lines(lines: list[str], diff_cmd: str) -> tuple[str, ...]:
    if len(lines) <= MAX_DIFF_LINES:
        return tuple(lines)
    extra = len(lines) - MAX_DIFF_LINES
    marker = f"@@ ... truncated ({extra} more lines; run: {diff_cmd}) @@"
    return (*lines[:MAX_DIFF_LINES], marker)


def _state_and_summary(ns: NameStatus, header: list[str]) -> tuple[str, list[str]]:
    if any(line.startswith("Binary files ") for line in header):
        summary = [ln for ln in header if ln.startswith("Binary files ")]
        return "binary", summary
    if ns.code == "R":
        return "renamed", [f"Renamed: {ns.old_path} -> {ns.new_path}"]
    if ns.code == "A":
        return "new", ["Empty file added"]
    if ns.code == "D":
        return "deleted", ["Empty file deleted"]
    mode = [ln for ln in header if ln.startswith(("old mode ", "new mode "))]
    return "changed", mode or ["Metadata changed (no text hunks)"]


def _count_hunk_lines(body: list[str]) -> tuple[int, int]:
    add_n = sum(1 for ln in body if ln.startswith("+"))
    del_n = sum(1 for ln in body if ln.startswith("-"))
    return add_n, del_n


def parse_unified_diff(
    raw_diff: str, name_statuses: list[NameStatus], diff_cmd_args: list[str]
) -> list[FileDiff]:
    parts = re.split(r"(?m)^(?=diff --git )", raw_diff)[1:]
    files: list[FileDiff] = []
    for idx, ns in enumerate(name_statuses):
        part = parts[idx] if idx < len(parts) else ""
        lines = part.rstrip("\n").split("\n") if part else []
        first_hunk = next(
            (i for i, ln in enumerate(lines) if ln.startswith("@@")), len(lines)
        )
        header, body = lines[:first_hunk], lines[first_hunk:]
        diff_cmd = shlex.join([*diff_cmd_args, "--", ns.new_path])
        state, fallback = _state_and_summary(ns, header)
        add_n, del_n = _count_hunk_lines(body)
        display = body if body else fallback
        files.append(
            FileDiff(
                path=ns.new_path,
                role=infer_role(ns.new_path),
                state=state,
                add=add_n,
                del_count=del_n,
                diff_cmd=diff_cmd,
                lines=_cap_lines(display, diff_cmd),
            )
        )
    return files


def parse_untracked_diff(rel: str, raw_diff: str) -> FileDiff:
    lines = raw_diff.rstrip("\n").split("\n") if raw_diff else []
    first = next((i for i, ln in enumerate(lines) if ln.startswith("@@")), len(lines))
    header, body = lines[:first], lines[first:]
    diff_cmd = shlex.join(["git", "diff", "--no-index", "--", "/dev/null", rel])
    if any(ln.startswith("Binary files ") for ln in header):
        return FileDiff(
            path=rel,
            role=infer_role(rel),
            state="binary",
            add=0,
            del_count=0,
            diff_cmd=diff_cmd,
            lines=tuple(ln for ln in header if ln.startswith("Binary files ")),
        )
    add_n, _ = _count_hunk_lines(body)
    display = body if body else ["Empty untracked file"]
    return FileDiff(
        path=rel,
        role=infer_role(rel),
        state="untracked",
        add=add_n,
        del_count=0,
        diff_cmd=diff_cmd,
        lines=_cap_lines(display, diff_cmd),
    )


def parse_commit_log(raw_meta: str, raw_numstats_z: str) -> tuple[CommitInfo, ...]:
    by_hash: dict[str, list[tuple[str, int, int]]] = {}
    cur = ""
    for token in raw_numstats_z.split("\0"):
        if not token:
            continue
        for line in token.splitlines():
            if line.startswith("@@@"):
                cur = line[3:].strip()
                by_hash[cur] = []
            elif cur and "\t" in line:
                parts = line.split("\t", 2)
                if len(parts) == 3 and parts[2]:
                    a = 0 if parts[0] == "-" else int(parts[0])
                    d = 0 if parts[1] == "-" else int(parts[1])
                    by_hash[cur].append((parts[2], a, d))

    commits: list[CommitInfo] = []
    for rec in raw_meta.split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        full, short, date, subject, body = rec.split("\x1f")
        short = short.strip()
        rows = by_hash.get(short, [])
        commits.append(
            CommitInfo(
                full_hash=full.strip(),
                short_hash=short,
                date=date.strip(),
                subject=subject.strip(),
                body=body.strip(),
                insertions=sum(a for _, a, _ in rows),
                deletions=sum(d for _, _, d in rows),
                paths=tuple(p for p, _, _ in rows),
            )
        )
    return tuple(commits)
