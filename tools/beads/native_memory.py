#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from toml_key_edit import UnsafeConfigError, restore_key


def report_unsafe(path: pathlib.Path, key: str) -> None:
    print(
        f"native_memory: cannot safely edit {path}; restore {key} by hand",
        file=sys.stderr,
    )


def restore(home: pathlib.Path, state: pathlib.Path) -> bool:
    if not state.exists():
        return True
    succeeded = True
    for relative, keys in json.loads(state.read_text()).items():
        for key, entry in keys.items():
            path = home / relative
            if not path.exists():
                continue
            try:
                path.write_text(restore_key(path.read_text(), key, entry))
            except UnsafeConfigError:
                report_unsafe(path, key)
                succeeded = False
    if succeeded:
        state.unlink()
    return succeeded


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["restore"])
    parser.add_argument("--home", type=pathlib.Path, required=True)
    parser.add_argument("--state", type=pathlib.Path, required=True)
    args = parser.parse_args()
    sys.exit(0 if restore(args.home, args.state) else 1)


if __name__ == "__main__":
    main()
