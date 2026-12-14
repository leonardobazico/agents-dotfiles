import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from inventory import MemoryEntry

CATEGORIES = (
    "project-fact",
    "personal",
    "cross-repo-preference",
    "agents-md-collision",
    "stale",
)
UNANSWERED_DECISION = "ask-agents-md"
DECISIONS = ("remember", "drop", "keep", UNANSWERED_DECISION)
PRIVATE_CATEGORIES = ("personal", "cross-repo-preference")


@dataclass(frozen=True)
class Decision:
    id: str
    category: str
    decision: str
    key: str | None = None
    text: str | None = None


def load_decisions(path: Path) -> list[Decision]:
    document = json.loads(path.read_text())
    return [Decision(**entry) for entry in document["entries"]]


def validate(
    decisions: list[Decision], inventory: dict[str, MemoryEntry], store: str
) -> list[str]:
    errors = []
    for decision in decisions:
        errors.extend(_entry_errors(decision, inventory, store))
    errors.extend(_duplicate_id_errors(decisions))
    errors.extend(_duplicate_key_errors(decisions))
    return errors


def _entry_errors(
    decision: Decision, inventory: dict[str, MemoryEntry], store: str
) -> list[str]:
    if decision.id not in inventory:
        return [f"{decision.id}: unknown id"]
    if decision.decision == UNANSWERED_DECISION:
        return [f"{decision.id}: unanswered {decision.decision}"]
    if decision.decision not in DECISIONS:
        return [f"{decision.id}: unknown decision {decision.decision}"]
    if decision.category not in CATEGORIES:
        return [f"{decision.id}: unknown category {decision.category}"]
    if decision.decision != "remember":
        return []
    return _remember_errors(decision, store)


def _remember_errors(decision: Decision, store: str) -> list[str]:
    if not (decision.key and decision.text):
        return [f"{decision.id}: remember needs key and text"]
    if store == "none":
        return [f"{decision.id}: this repo has no beads store"]
    if store == "shared" and decision.category in PRIVATE_CATEGORIES:
        return [f"{decision.id}: {decision.category} cannot go into a shared store"]
    return []


def _duplicate_id_errors(decisions: list[Decision]) -> list[str]:
    counts = Counter(decision.id for decision in decisions)
    return [f"{id}: listed more than once" for id, count in counts.items() if count > 1]


def _duplicate_key_errors(decisions: list[Decision]) -> list[str]:
    seen: dict[str | None, str] = {}
    errors = []
    for decision in decisions:
        if decision.decision != "remember":
            continue
        if decision.key in seen:
            errors.append(f"{decision.id}: duplicates key of {seen[decision.key]}")
        seen.setdefault(decision.key, decision.id)
    return errors
