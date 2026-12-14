#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

from inventory import MemoryEntry, RepositoryError, find_repo_root
from sources import claude


def collect_inventory(home: Path, repo: Path) -> list[MemoryEntry]:
    return claude.discover(home.resolve(), repo)


def add_location_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--home", type=Path, default=Path.home())


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Print this repo's native Claude memories as JSON"
    )
    add_location_arguments(parser)
    args = parser.parse_args(argv)
    try:
        entries = collect_inventory(args.home, find_repo_root(args.repo))
    except RepositoryError as error:
        print(f"discover: {error}", file=sys.stderr)
        return 1
    print(json.dumps([entry.to_json() for entry in entries], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
