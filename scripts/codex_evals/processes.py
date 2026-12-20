import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Launch:
    env: dict[str, str] | None = None
    cwd: Path | None = None


DEFAULT_LAUNCH = Launch()


class Process:
    @classmethod
    def create(cls):
        return cls()

    def run(self, command: list[str], launch: Launch = DEFAULT_LAUNCH, /) -> str:
        completed = subprocess.run(
            command,
            env=launch.env,
            cwd=launch.cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"{command[0]} exited {completed.returncode}: {completed.stderr}"
            )
        return completed.stdout


class StubbedProcess:
    def __init__(self, outputs: list[str]):
        self.outputs = list(outputs)
        self.launches: list[Launch] = []

    def run(
        self,
        _command: list[str],
        launch: Launch = DEFAULT_LAUNCH,
        /,
    ) -> str:
        self.launches.append(launch)
        if len(self.outputs) > 1:
            return self.outputs.pop(0)
        return self.outputs[0]

    def track_launches(self) -> list[Launch]:
        return self.launches


class GitStatus:
    @classmethod
    def create(cls):
        return cls(Process.create())

    @classmethod
    def create_null(cls, outputs: list[str]):
        return cls(StubbedProcess(outputs or [""]))

    def __init__(self, process):
        self.process = process
        self.reads: list[Path] = []

    def porcelain(self, repo: Path) -> str:
        self.reads.append(repo)
        return self.process.run(["git", "-C", str(repo), "status", "--porcelain"])

    def track_reads(self) -> list[Path]:
        return self.reads
