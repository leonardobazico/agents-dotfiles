import os
import tempfile
from pathlib import Path

from codex_evals.processes import Launch, Process, StubbedProcess
from codex_evals.traces import Trace, parse_trace

USAGE_LOGGING_OFF = {"AGENTS_DOTFILES_USAGE_OFF": "1"}


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def build_skill_free_home(home: Path) -> None:
    (home / ".codex").mkdir()
    for name in ("auth.json", "config.toml"):
        (home / ".codex" / name).symlink_to(codex_home() / name)


def skill_free_environment(home: Path) -> dict[str, str]:
    isolated = {"HOME": str(home), "CODEX_HOME": str(home / ".codex")}
    return {**os.environ, **USAGE_LOGGING_OFF, **isolated}


def list_home_files(home: str | None) -> list[str]:
    if home is None:
        return []
    paths = Path(home).rglob("*")
    return sorted(str(p.relative_to(home)) for p in paths if p.is_file())


def describe_run(prompt: str, repo: Path, env: dict[str, str] | None) -> dict:
    environment = env or {}
    return {
        "prompt": prompt,
        "repo": str(repo),
        "home": environment.get("HOME"),
        "codex_home": environment.get("CODEX_HOME"),
        "home_files": list_home_files(environment.get("HOME")),
    }


class CodexAgent:
    @classmethod
    def create(cls, model: str, without_skill: bool = False):
        return cls(Process.create(), model, without_skill)

    @classmethod
    def create_null(cls, traces: list[Trace], without_skill: bool = False):
        traces = traces or [Trace([], "", "")]
        outputs = [t.events_jsonl for t in traces]
        return cls(StubbedProcess(outputs), "null", without_skill)

    def __init__(self, process, model: str, without_skill: bool):
        self.process = process
        self.model = model
        self.without_skill = without_skill
        self.runs: list[dict] = []

    def run(self, prompt: str, repo: Path) -> Trace:
        command = ["codex", "exec", "--model", self.model, "--sandbox", "read-only"]
        command += ["--json", "-C", str(repo), prompt]
        if not self.without_skill:
            self.runs.append(describe_run(prompt, repo, None))
            launch = Launch(env={**os.environ, **USAGE_LOGGING_OFF})
            return parse_trace(self.process.run(command, launch))
        return self.run_without_skill(prompt, repo, command)

    def run_without_skill(self, prompt: str, repo: Path, command: list[str]) -> Trace:
        with tempfile.TemporaryDirectory(prefix="codex-without-skill-") as home:
            build_skill_free_home(Path(home))
            env = skill_free_environment(Path(home))
            self.runs.append(describe_run(prompt, repo, env))
            return parse_trace(self.process.run(command, Launch(env=env)))

    def track_runs(self) -> list[dict]:
        return self.runs
