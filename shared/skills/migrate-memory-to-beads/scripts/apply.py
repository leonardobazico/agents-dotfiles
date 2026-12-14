#!/usr/bin/env python3
import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from beads_store import BeadsError, BeadsStore
from decisions import Decision, load_decisions, validate
from discover import add_location_arguments, collect_inventory
from inventory import MemoryEntry, RepositoryError, classify_store, find_repo_root
from sources.claude import remove_source


@dataclass
class Report:
    applied: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def apply(
    decisions: list[Decision], inventory: dict[str, MemoryEntry], store: BeadsStore
) -> Report:
    report = Report()
    for decision in decisions:
        outcome = _apply_decision(decision, inventory.get(decision.id), store)
        getattr(report, outcome).append(decision.id)
    return report


def _apply_decision(
    decision: Decision, entry: MemoryEntry | None, store: BeadsStore
) -> str:
    if entry is None:
        return "skipped"
    if decision.decision == "keep":
        return "kept"
    try:
        return _migrate_entry(decision, entry, store)
    except (BeadsError, OSError):
        return "errors"


def _migrate_entry(decision: Decision, entry: MemoryEntry, store: BeadsStore) -> str:
    if decision.decision not in ("remember", "drop"):
        return "errors"
    if decision.decision == "remember" and not _write_verified(decision, store):
        return "errors"
    remove_source(entry)
    return "applied"


def _write_verified(decision: Decision, store: BeadsStore) -> bool:
    existing = store.recall(decision.key)
    if existing is None:
        store.remember(decision.key, decision.text)
        existing = store.recall(decision.key)
    return existing == decision.text


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply a reviewed decisions file")
    parser.add_argument("decisions", type=Path)
    add_location_arguments(parser)
    return parser.parse_args(argv)


def main(
    argv: list[str], open_store: Callable[[Path], BeadsStore] = BeadsStore.create
) -> int:
    args = parse_args(argv)
    try:
        repo = find_repo_root(args.repo)
    except RepositoryError as error:
        print(f"apply: {error}", file=sys.stderr)
        return 1
    decisions = load_decisions(args.decisions)
    inventory = {entry.id: entry for entry in collect_inventory(args.home, repo)}
    pending = [decision for decision in decisions if decision.id in inventory]
    errors = validate(pending, inventory, classify_store(repo))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    report = apply(decisions, inventory, open_store(repo))
    print(json.dumps(asdict(report), indent=2))
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
