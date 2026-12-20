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
    "cursor-plugins/pstack/0.15.51": ("correct", "swarm", "poteto-mode"),
    "claude-plugins-official/superpowers/7.0.2": ("brainstorming",),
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
        cache = self.home / ".claude/plugins/cache"
        for plugin_dir, skills in PLUGIN_SKILLS.items():
            for skill in skills:
                make_skill(cache / plugin_dir / "skills", skill)

    def build_fake_repo(self):
        make_skill(self.repo / "shared/skills", REPO_SKILL)
        make_skill(self.repo / "shared/skills", "templates")
        package = self.repo / "tools/usage"
        shutil.copytree(USAGE_PACKAGE / "bin", package / "bin")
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

    def run_claude(self, payload, **extra_env: str):
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return self.run_command([str(self.usage_log), "claude"], stdin, **extra_env)

    def log_lines(self) -> list[str]:
        log = self.state_home / "agents-dotfiles/usage.tsv"
        return log.read_text().splitlines() if log.exists() else []

    def machine_id(self) -> str:
        return (self.state_home / "agents-dotfiles/machine-id").read_text().strip()

    def assert_silent_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
