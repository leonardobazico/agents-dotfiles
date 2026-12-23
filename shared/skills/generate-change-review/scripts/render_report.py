#!/usr/bin/env python3
"""Render a validated review spec and live git diff into a single-file HTML report."""

from __future__ import annotations

import argparse
import html
import json
import shlex
import subprocess
import sys
from pathlib import Path

from git_exec import InvalidTargetError
from git_scope import (
    EmptyDiffError,
    add_target_arguments,
    collect_changes,
    target_from_args,
)
from output_path import (
    UnignoredOutputError,
    build_slug,
    resolve_output_path,
    write_output_file,
)
from spec_validation import SpecValidationError, build_report_payload

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def render_html(payload: dict) -> str:
    serialized = (
        json.dumps(payload, ensure_ascii=True)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    escaped_title = html.escape(str(payload["meta"]["title"]), quote=True)
    page = (TEMPLATES_DIR / "page.html").read_text(encoding="utf-8")
    css = (TEMPLATES_DIR / "styles.css").read_text(encoding="utf-8")
    js = (TEMPLATES_DIR / "app.js").read_text(encoding="utf-8")
    rendered = page.replace("__REVIEW_DATA_JSON__", serialized, 1)
    rendered = rendered.replace("/*__CSS__*/", css, 1)
    rendered = rendered.replace("/*__JS__*/", js, 1)
    return rendered.replace("__TITLE__", escaped_title, 1)


def _target_cli_tokens(args: argparse.Namespace) -> list[str]:
    if args.rev_range:
        return ["--range", args.rev_range]
    if args.commit:
        return ["--commit", args.commit]
    if args.staged:
        return ["--staged"]
    return ["--uncommitted"]


def _regenerate_command(repo: Path, spec_path: Path, args: argparse.Namespace) -> str:
    tokens = [
        "python3",
        str(Path(__file__).resolve()),
        "--repo",
        str(repo),
        "--spec",
        str(spec_path),
        *_target_cli_tokens(args),
    ]
    if args.files:
        tokens.extend(["--files", *args.files])
    if args.output:
        tokens.extend(["--output", args.output])
    if args.allow_tracked:
        tokens.append("--allow-tracked")
    if args.temp_root:
        tokens.extend(["--temp-root", args.temp_root])
    return shlex.join(tokens)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_target_arguments(parser)
    parser.add_argument("--spec", required=True, help="Path to JSON review spec")
    parser.add_argument(
        "--output", help="Optional explicit non-tracked output HTML path"
    )
    parser.add_argument(
        "--allow-tracked", action="store_true", help="Allow tracked output"
    )
    parser.add_argument("--temp-root", help="Override fallback temp directory")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    spec_path = Path(args.spec).resolve()
    try:
        changes = collect_changes(repo, target_from_args(args))
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        out_path = resolve_output_path(
            repo,
            slug=build_slug(changes.slug_source),
            explicit=Path(args.output) if args.output else None,
            allow_tracked=args.allow_tracked,
            temp_root=Path(args.temp_root) if args.temp_root else None,
        )
        regen_cmd = _regenerate_command(repo, spec_path, args)
        payload = build_report_payload(changes, spec, regenerate_cmd=regen_cmd)
        write_output_file(out_path, render_html(payload))
    except (
        EmptyDiffError,
        InvalidTargetError,
        SpecValidationError,
        UnignoredOutputError,
        json.JSONDecodeError,
        subprocess.CalledProcessError,
        RuntimeError,
        OSError,
    ) as err:
        detail = (
            err.stderr.strip()
            if isinstance(err, subprocess.CalledProcessError)
            else str(err)
        )
        print(f"render_report: {detail}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {
                "outputPath": str(out_path),
                "sizeBytes": out_path.stat().st_size,
                "steps": len(payload["steps"]),
                "filesChanged": payload["meta"]["filesChanged"],
                "mustRunChecks": sum(
                    1 for v in payload["verifications"] if v["tier"] == "must-run"
                ),
                "verifiedChecks": sum(
                    1 for v in payload["verifications"] if v["tier"] == "agent-verified"
                ),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
