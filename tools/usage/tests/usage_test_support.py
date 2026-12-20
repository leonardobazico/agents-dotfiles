import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
USAGE_PACKAGE = REPO / "tools/usage"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
USAGE_OFF_VARIABLE = "AGENTS_DOTFILES_USAGE_OFF"
PLUGIN_SKILLS = {
    ".claude/plugins/cache/cursor-plugins/pstack/0.15.51": (
        "correct",
        "swarm",
        "poteto-mode",
    ),
    ".claude/plugins/cache/claude-plugins-official/superpowers/7.0.2": (
        "brainstorming",
    ),
    ".codex/plugins/cache/agents-dotfiles-adapted/pstack/0.15.51": ("correct",),
    ".codex/plugins/cache/openai-curated-remote/superpowers/7.1.0": ("brainstorming",),
    ".gemini/config/plugins/pstack": ("correct",),
    ".gemini/config/plugins/superpowers": ("brainstorming",),
    ".gemini/config/plugins/other-plugin": ("hidden",),
    ".cache/opencode/npm/git-superpowers-0a1b2c/1/node_modules/superpowers": (
        "brainstorming",
    ),
}
REPO_SKILL = "fake-repo-skill"


def read_fixture(agent: str, name: str) -> dict:
    return json.loads((FIXTURES / agent / f"{name}.json").read_text())


def committed_usage_hooks(settings_path: Path) -> dict[str, tuple[str, str]]:
    settings = json.loads(settings_path.read_text())
    return {
        event: (group.get("matcher", ""), hook["command"])
        for event, groups in settings["hooks"].items()
        for group in groups
        for hook in group["hooks"]
        if "usage-log" in hook["command"]
    }


def kind_name_invoked_by(line: str) -> list[str]:
    return line.split("\t")[4:]


def make_skill(skills_dir: Path, name: str) -> None:
    (skills_dir / name).mkdir(parents=True)
    (skills_dir / name / "SKILL.md").write_text(f"---\nname: {name}\n---\n")


class UsageHomeTestCase(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        root = Path(temporary_directory.name)
        self.home = root / "home"
        self.state_home = root / "state"
        self.repo = root / "repo"
        self.usage_log = self.repo / "tools/usage/bin/usage-log"
        self.build_plugin_caches()
        self.build_fake_repo()

    def build_plugin_caches(self):
        for plugin_dir, skills in PLUGIN_SKILLS.items():
            for skill in skills:
                make_skill(self.home / plugin_dir / "skills", skill)

    def build_fake_repo(self):
        make_skill(self.repo / "shared/skills", REPO_SKILL)
        make_skill(self.repo / "shared/skills", "templates")
        package = self.repo / "tools/usage"
        shutil.copytree(USAGE_PACKAGE / "bin", package / "bin")
        shutil.copy(USAGE_PACKAGE / "agents-md-rules.tsv", package)
        shutil.copytree(
            USAGE_PACKAGE / "usage_log",
            package / "usage_log",
            ignore=shutil.ignore_patterns("__pycache__"),
        )

    def environment(self, **extra: str) -> dict[str, str]:
        inherited = {k: v for k, v in os.environ.items() if k != USAGE_OFF_VARIABLE}
        isolated = {"HOME": str(self.home), "XDG_STATE_HOME": str(self.state_home)}
        return {**inherited, **isolated, **extra}

    def run_command(self, command: list[str], stdin: str, **extra_env: str):
        return subprocess.run(
            command,
            input=stdin,
            env=self.environment(**extra_env),
            capture_output=True,
            text=True,
        )

    def run_agent(self, agent: str, payload, **extra_env: str):
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return self.run_command([str(self.usage_log), agent], stdin, **extra_env)

    def run_claude(self, payload, **extra_env: str):
        return self.run_agent("claude", payload, **extra_env)

    def run_codex(self, payload, **extra_env: str):
        return self.run_agent("codex", payload, **extra_env)

    def run_agy(self, payload, **extra_env: str):
        return self.run_agent("agy", payload, **extra_env)

    def logged(self) -> list[list[str]]:
        return [kind_name_invoked_by(line) for line in self.log_lines()]

    def log_lines(self) -> list[str]:
        log = self.state_home / "agents-dotfiles/usage.tsv"
        return log.read_text().splitlines() if log.exists() else []

    def machine_id(self) -> str:
        return (self.state_home / "agents-dotfiles/machine-id").read_text().strip()

    def assert_silent_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")


class CommittedHooksTestCase(UsageHomeTestCase):
    config_path: Path

    def setUp(self):
        super().setUp()
        self.hooks = committed_usage_hooks(self.config_path)

    def run_committed_hooks(self, steps: list[tuple[str, dict]]) -> list[list[str]]:
        (self.home / ".local/bin").mkdir(parents=True)
        (self.home / ".local/bin/usage-log").symlink_to(self.usage_log)
        for event, payload in steps:
            _, command = self.hooks[event]
            result = self.run_command(["/bin/bash", "-c", command], json.dumps(payload))

            self.assert_silent_success(result)
        return [kind_name_invoked_by(line) for line in self.log_lines()]

    def assert_committed_hooks_exit_zero_without_the_binary(self):
        for _, command in self.hooks.values():
            result = self.run_command(["/bin/bash", "-c", command], "{}")

            self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])
