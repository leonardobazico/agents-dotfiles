from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Optional

MACHINE_LABELS_KEY = "machine-labels"
SUMMARY_LABEL = "usage-summary"
MISSING_MEMORY_EXIT_CODE = 1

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
    def create_null(cls, machine_labels: dict[str, str] | None = None) -> BeadsCli:
        recalled = {
            "found": machine_labels is not None,
            "value": json.dumps(machine_labels),
        }

        def run(command: list[str], _stdin: str | None) -> subprocess.CompletedProcess:
            stdout = json.dumps(recalled) if command[1:2] == ["recall"] else ""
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

    def push(self) -> None:
        self._write(["make", "beads-push"], None)

    def track_commands(self) -> list[list[str]]:
        return [list(command) for command in self._commands]

    def _write(self, command: list[str], stdin: str | None) -> None:
        self._commands.append(command)
        self._checked(command, stdin)

    def _checked(
        self, command: list[str], stdin: str | None, tolerated_exit_code: int = 0
    ) -> subprocess.CompletedProcess:
        result = self._run(command, stdin)
        if result.returncode in (0, tolerated_exit_code):
            return result
        raise BeadsError(
            f"{' '.join(command[:2])} failed ({result.returncode}): {result.stderr}"
        )
