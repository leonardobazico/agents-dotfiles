#!/usr/bin/env python3
"""Print a JSON inventory of changes for any git range, commit, or working tree."""

from __future__ import annotations

import argparse
import json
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
from output_path import UnignoredOutputError, build_slug, resolve_output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_target_arguments(parser)
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        changes = collect_changes(repo, target_from_args(args))
        suggested = resolve_output_path(repo, slug=build_slug(changes.slug_source))
    except (
        EmptyDiffError,
        InvalidTargetError,
        UnignoredOutputError,
        subprocess.CalledProcessError,
        RuntimeError,
    ) as err:
        detail = (
            err.stderr.strip()
            if isinstance(err, subprocess.CalledProcessError)
            else str(err)
        )
        print(f"inspect_changes: {detail}", file=sys.stderr)
        return 1

    payload = {
        "meta": {
            **changes.summary_meta(),
            "suggestedOutputPath": str(suggested),
        },
        "commits": [
            {
                "hash": c.short_hash,
                "date": c.date,
                "subject": c.subject,
                "insertions": c.insertions,
                "deletions": c.deletions,
                "paths": list(c.paths),
            }
            for c in changes.commits
        ],
        "files": [
            {
                "path": f.path,
                "role": f.role,
                "state": f.state,
                "add": f.add,
                "del": f.del_count,
            }
            for f in changes.files
        ],
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
