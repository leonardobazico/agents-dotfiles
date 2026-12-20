from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Optional

MACHINE_LABELS_KEY = "machine-labels"
SUMMARY_LABEL = "usage-summary"
MISSING_MEMORY_EXIT_CODE = 1
REVIEW_LABEL = "usage-review"
OPEN_STATUSES = "open,in_progress,blocked,deferred"
NULL_ISSUE_ID = "null-1"
REVIEW_STEPS = """\
Monthly review of skill and global AGENTS.md rule usage, per ADR-001.

1. On each machine, run `make usage-summary` and confirm it.
2. Read the `usage-summary` chores since the last review.
3. Per skill: uses and sessions with any use, by agent and machine.
4. Per rule: its enforcer and check firings, or `not wired`.
5. List unmeasured agents and machines, and counts that include subagents.
6. Decide per skill and rule whether to keep, change, or remove it.
7. Run `make usage-review-next` to close this review and create the next.
"""

Runner = Callable[[list[str], Optional[str]], subprocess.CompletedProcess]


class BeadsError(RuntimeError):
    pass


class BeadsCli:
    @classmethod
    def create(cls, repo_root: Path) -> BeadsCli:
        def run(command: list[str], stdin: str | None) -> subprocess.CompletedProcess:
            capture = command[0] == "bd"
            return subprocess.run(
                command, cwd=repo_root, input=stdin, capture_output=capture, text=True
            )

        return cls(run)

    @classmethod
    def create_null(
        cls,
        machine_labels: dict[str, str] | None = None,
        open_reviews: list[str] | None = None,
    ) -> BeadsCli:
        recalled = {
            "found": machine_labels is not None,
            "value": json.dumps(machine_labels),
        }
        replies = {
            "recall": json.dumps(recalled),
            "list": json.dumps([{"id": issue} for issue in open_reviews or []]),
            "create": f"{NULL_ISSUE_ID}\n",
        }

        def run(command: list[str], _stdin: str | None) -> subprocess.CompletedProcess:
            stdout = replies.get(command[1], "")
            return subprocess.CompletedProcess(command, 0, stdout, "")

        return cls(run)

    def __init__(self, run: Runner):
        self._run = run
        self._commands: list[list[str]] = []

    def label_for(self, machine: str) -> str:
        command = ["bd", "recall", MACHINE_LABELS_KEY, "--json"]
        result = self._checked(command, None, MISSING_MEMORY_EXIT_CODE)
        if not result.stdout.strip():
            return machine
        recalled = json.loads(result.stdout)
        if not recalled["found"]:
            return machine
        return json.loads(recalled["value"]).get(machine, machine)

    def record_summary(self, title: str, body: str) -> None:
        command = [
            "bd",
            "create",
            title,
            "--type=chore",
            "--labels",
            SUMMARY_LABEL,
            "--stdin",
        ]
        self._write(command, body)

    def open_reviews(self) -> list[str]:
        command = ["bd", "list", "--label", REVIEW_LABEL, "--status", OPEN_STATUSES]
        listed = self._checked([*command, "--brief", "--limit", "0", "--json"], None)
        return [issue["id"] for issue in json.loads(listed.stdout)]

    def close(self, issue_id: str) -> None:
        self._write(["bd", "close", issue_id], None)

    def create_review(self, due: date) -> str:
        command = [
            "bd",
            "create",
            "--type=task",
            "--labels",
            REVIEW_LABEL,
            "--title",
            f"Monthly skill and rule review {due:%Y-%m}",
            "--stdin",
            "--silent",
        ]
        issue_id = self._write(command, REVIEW_STEPS).stdout.strip()
        self._write(["bd", "defer", issue_id, "--until", due.isoformat()], None)
        return issue_id

    def push(self) -> None:
        self._write(["make", "beads-push"], None)

    def track_commands(self) -> list[list[str]]:
        return [list(command) for command in self._commands]

    def _write(
        self, command: list[str], stdin: str | None
    ) -> subprocess.CompletedProcess:
        self._commands.append(command)
        return self._checked(command, stdin)

    def _checked(
        self, command: list[str], stdin: str | None, tolerated_exit_code: int = 0
    ) -> subprocess.CompletedProcess:
        result = self._run(command, stdin)
        if result.returncode in (0, tolerated_exit_code):
            return result
        raise BeadsError(
            f"{' '.join(command[:2])} failed ({result.returncode}): {result.stderr}"
        )
