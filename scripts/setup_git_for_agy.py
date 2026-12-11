#!/usr/bin/env python3
import json
import os
import shutil
import sys
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from git_config_paths import collect_git_config_paths

ALREADY_CONFIGURED_MSG = (
    "All git config paths are already configured; nothing to update."
)


def format_read_rules(paths: list[Path]) -> list[str]:
    rules: list[str] = []
    for path in paths:
        text = str(path)
        if ")" in text:
            raise ValueError(f"path contains ')': {text}")
        rules.append(f"read_file({text})")
    return rules


def load_settings(settings_path: Path) -> dict:
    if not settings_path.exists():
        return {}
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"failed to load {settings_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"expected JSON object in {settings_path}")
    if "permissions" in data and not isinstance(data["permissions"], dict):
        raise ValueError(f"expected 'permissions' object in {settings_path}")
    permissions = data.get("permissions")
    if (
        isinstance(permissions, dict)
        and "allow" in permissions
        and not isinstance(permissions["allow"], list)
    ):
        raise ValueError(f"expected 'permissions.allow' list in {settings_path}")
    return data


def compute_missing_rules(settings: dict, rules: list[str]) -> list[str]:
    allow = settings.get("permissions", {}).get("allow", [])
    existing = {item for item in allow if isinstance(item, str)}
    return [rule for rule in rules if rule not in existing]


def select_additions(
    settings_path: Path,
    rules: list[str],
    prompt_fn: Callable[[str], str],
    stdout: TextIO = sys.stdout,
) -> list[str]:
    print(f"Target settings file: {settings_path}", file=stdout)
    print(
        "Note: close Antigravity before modifying settings.json to avoid overwrites.",
        file=stdout,
    )
    selected: list[str] = []
    for rule in rules:
        try:
            answer = prompt_fn(f"Add {rule}? [y/N] ")
        except EOFError:
            return []
        if answer.strip().lower() in {"y", "yes"}:
            selected.append(rule)
    return selected


def backup_settings(target_path: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = target_path.parent / f"settings.bkp{stamp}.json"
    shutil.copy2(target_path, backup_path)
    return backup_path


def write_settings(target_path: Path, settings: dict) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    target_path.write_text(payload, encoding="utf-8")


def _apply_confirmed_rules(
    settings_path: Path, rules: list[str], stdout: TextIO
) -> None:
    target_path = settings_path.resolve()
    settings = load_settings(target_path)
    missing = compute_missing_rules(settings, rules)
    if not missing:
        print(ALREADY_CONFIGURED_MSG, file=stdout)
        return
    if target_path.exists():
        backup_path = backup_settings(target_path)
        print(f"Backed up settings to {backup_path}", file=stdout)
    permissions = settings.setdefault("permissions", {})
    allow = permissions.setdefault("allow", [])
    allow.extend(missing)
    write_settings(target_path, settings)
    print(f"Updated {target_path}", file=stdout)


def _resolve_env_paths(env: Mapping[str, str]) -> tuple[Path, Path | None, Path]:
    home = Path(env["HOME"]) if "HOME" in env else Path.home()
    xdg_raw = env.get("XDG_CONFIG_HOME")
    xdg_home = Path(xdg_raw) if xdg_raw else None
    settings_path = home / ".gemini" / "antigravity-cli" / "settings.json"
    return home, xdg_home, settings_path


def main(
    env: Mapping[str, str] | None = None,
    prompt_fn: Callable[[str], str] = input,
) -> int:
    home, xdg_home, settings_path = _resolve_env_paths(
        os.environ if env is None else env
    )
    try:
        paths = collect_git_config_paths(
            home, xdg_config_home=xdg_home, stderr=sys.stderr
        )
        if not paths:
            print("No external git config paths found; nothing to update.")
            return 0
        rules = format_read_rules(paths)
        settings = load_settings(settings_path)
        missing = compute_missing_rules(settings, rules)
        if not missing:
            print(ALREADY_CONFIGURED_MSG)
            return 0
        selected = select_additions(
            settings_path, missing, prompt_fn, stdout=sys.stdout
        )
        if not selected:
            print("No entries selected; nothing to update.")
            return 0
        _apply_confirmed_rules(settings_path, selected, sys.stdout)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
