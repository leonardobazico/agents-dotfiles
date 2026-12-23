from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone

from check_validation import (
    SpecValidationError,
    validate_id_items,
    validate_verifications,
)
from git_diff_parser import FileDiff
from git_scope import ChangeSet

STEP_COLORS = ("#b45309", "#1a56a8", "#0f766e", "#6d28d9", "#475569", "#be123c")
ROLE_ORDER = {"config": 0, "prod": 1, "docs": 2, "test": 3}
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

__all__ = ["SpecValidationError", "build_report_payload"]


def _file_record(f: FileDiff, role: str, is_superseded: bool) -> dict:
    return {
        "path": f.path,
        "role": role,
        "state": f.state,
        "superseded": is_superseded,
        "add": f.add,
        "del": f.del_count,
        "diffCmd": f.diff_cmd,
        "lines": list(f.lines),
    }


def _step_commits(changes: ChangeSet, step_paths: set[str]) -> list[dict]:
    return [
        {
            "hash": c.short_hash,
            "date": c.date,
            "subject": c.subject,
            "body": c.body,
            "insertions": c.insertions,
            "deletions": c.deletions,
            "showCmd": f"git show {c.short_hash}",
        }
        for c in changes.commits
        if step_paths.intersection(c.paths)
    ]


def _validated_color(raw: object, idx: int) -> str:
    if raw is None or raw == "":
        return STEP_COLORS[idx % len(STEP_COLORS)]
    if not isinstance(raw, str) or not HEX_COLOR_RE.match(raw):
        raise SpecValidationError(f"Step #{idx + 1} invalid hex color: {raw!r}")
    return raw


def _build_step_record(
    idx: int, step: dict, step_files: list[dict], changes: ChangeSet
) -> dict:
    step_files.sort(
        key=lambda x: (ROLE_ORDER.get(x["role"], 9), int(x["superseded"]), x["path"])
    )
    role_counts = {
        "focus": sum(1 for f in step_files if f["role"] in ("config", "prod")),
        "docs": sum(1 for f in step_files if f["role"] == "docs"),
        "test": sum(1 for f in step_files if f["role"] == "test"),
        "all": len(step_files),
    }
    return {
        "id": step["id"],
        "order": idx + 1,
        "title": step["title"],
        "shortTitle": step.get("shortTitle") or step["title"],
        "color": _validated_color(step.get("color"), idx),
        "defaultFilter": "focus" if role_counts["focus"] > 0 else "all",
        "callout": step.get("callout"),
        "why": step["why"],
        "lookFor": list(step.get("lookFor") or ()),
        "historyNote": step.get("historyNote") or "",
        "fileCount": len(step_files),
        "roleCounts": role_counts,
        "insertions": sum(f["add"] for f in step_files),
        "deletions": sum(f["del"] for f in step_files),
        "commits": _step_commits(changes, {f["path"] for f in step_files}),
        "files": step_files,
    }


def _collect_step_files(
    step: dict,
    by_path: dict[str, FileDiff],
    role_overrides: dict[str, str],
    seen: set[str],
) -> tuple[list[dict], list[str], list[str]]:
    raw_files = step["files"]
    if not isinstance(raw_files, list) or not all(
        isinstance(p, str) for p in raw_files
    ):
        raise SpecValidationError(f"Step {step['id']!r} 'files' must be a path list.")
    step_files, duplicates, unknown = [], [], []
    superseded = set(step.get("supersededFiles") or ())
    for path in raw_files:
        if path in seen:
            duplicates.append(path)
        elif path not in by_path:
            unknown.append(path)
        else:
            seen.add(path)
            f = by_path[path]
            step_files.append(
                _file_record(f, role_overrides.get(path, f.role), path in superseded)
            )
    return step_files, duplicates, unknown


def _assert_partition(
    duplicates: list[str], unknown: list[str], missing: list[str]
) -> None:
    errors = []
    if duplicates:
        errors.append(f"Duplicate files across steps: {', '.join(sorted(duplicates))}")
    if unknown:
        errors.append(f"Files not in git diff: {', '.join(sorted(unknown))}")
    if missing:
        errors.append(f"Unassigned files missing from steps: {', '.join(missing)}")
    if errors:
        raise SpecValidationError("; ".join(errors))


def _validate_steps(
    changes: ChangeSet, raw_steps: list[dict], role_overrides: dict[str, str]
) -> list[dict]:
    if not raw_steps:
        raise SpecValidationError("Spec must define at least one step.")
    by_path = {f.path: f for f in changes.files}
    seen_paths: set[str] = set()
    seen_ids: set[str] = set()
    duplicates, unknown, built = [], [], []
    for idx, step in enumerate(raw_steps):
        for req in ("id", "title", "why", "files"):
            if not step.get(req):
                raise SpecValidationError(f"Step #{idx + 1} missing required '{req}'.")
        if step["id"] in seen_ids:
            raise SpecValidationError(f"Duplicate step id: {step['id']!r}")
        seen_ids.add(step["id"])
        step_files, dups, unk = _collect_step_files(
            step, by_path, role_overrides, seen_paths
        )
        duplicates.extend(dups)
        unknown.extend(unk)
        built.append(_build_step_record(idx, step, step_files, changes))
    _assert_partition(duplicates, unknown, sorted(set(by_path) - seen_paths))
    return built


def build_report_payload(
    changes: ChangeSet, spec: dict, *, regenerate_cmd: str
) -> dict:
    pinned = spec.get("snapshotId")
    if pinned and pinned != changes.snapshot_id:
        raise SpecValidationError(
            f"Spec snapshotId {pinned!r} does not match {changes.snapshot_id!r}."
        )
    role_overrides = dict(spec.get("roleOverrides") or {})
    steps = _validate_steps(changes, list(spec.get("steps") or ()), role_overrides)
    verifications = validate_verifications(
        list(spec.get("verifications") or ()),
        changes.head_ref,
        {s["id"] for s in steps},
    )
    rulings = validate_id_items(list(spec.get("rulings") or ()), "Ruling", "decision")
    deferred = validate_id_items(list(spec.get("deferred") or ()), "Deferred", "text")
    state_input = {
        "snap": changes.snapshot_id,
        "v": [(v["id"], v["tier"], v["command"]) for v in verifications],
    }
    state_hash = hashlib.sha256(
        json.dumps(state_input, sort_keys=True).encode()
    ).hexdigest()[:12]
    return {
        "meta": {
            "title": spec.get("title") or f"Change Review: {changes.target_label}",
            **changes.summary_meta(),
            "stateFingerprint": state_hash,
            "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "regenerateCmd": regenerate_cmd,
        },
        "steps": steps,
        "verifications": verifications,
        "findings": list(spec.get("findings") or ()),
        "rulings": rulings,
        "deferred": deferred,
        "followUp": spec.get("followUp"),
    }
