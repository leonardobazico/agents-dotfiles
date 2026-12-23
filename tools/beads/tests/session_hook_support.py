import json
import os
import pathlib
import subprocess
import tempfile
import unittest

from beads_test_support import BEADS_BIN, REPO


def session_hook_commands() -> dict[str, str]:
    claude = json.loads((REPO / "harnesses/claude/settings.json").read_text())
    codex = json.loads((REPO / "harnesses/codex/hooks.json").read_text())
    antigravity = json.loads((REPO / "tools/beads/antigravity/hooks.json").read_text())
    return {
        "claude": claude["hooks"]["SessionStart"][0]["hooks"][1]["command"],
        "codex": codex["hooks"]["SessionStart"][0]["hooks"][0]["command"],
        "antigravity": antigravity["beads"]["SessionStart"][0]["command"],
    }


CODEX_COMPACTION_EVENTS = ("PreCompact", "PostCompact", "UserPromptSubmit")


def codex_hook_command(event: str) -> str:
    codex = json.loads((REPO / "harnesses/codex/hooks.json").read_text())
    return codex["hooks"][event][0]["hooks"][0]["command"]


def run_hook(command: str, cwd: str, home: str, path: str | None = None):
    env = {
        **os.environ,
        "HOME": home,
        "XDG_CONFIG_HOME": home,
        "CODEX_HOME": home,
        "PATH": path or f"{BEADS_BIN}{os.pathsep}{os.environ['PATH']}",
    }
    return subprocess.run(
        ["/bin/bash", "-c", command],
        input="{}",
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


def added_context(stdout: str, harness: str = "claude") -> str:
    if not stdout.strip():
        return ""
    payload = json.loads(stdout)
    if harness == "antigravity":
        return payload["injectSteps"][0]["systemMessage"]["systemMessage"]
    return payload["hookSpecificOutput"]["additionalContext"]


class SessionHookTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.home = str(self.root / "home")
        os.mkdir(self.home)

    def make_dir(self, name: str, git: bool = False) -> str:
        path = self.root / name
        path.mkdir(parents=True)
        if git:
            subprocess.run(["git", "init", "-q", str(path)], check=True)
        return str(path)

    def assert_adds_no_context(self, result, harness: str = "claude"):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(added_context(result.stdout, harness), "")

    def run_bd(self, repo: str, *arguments: str):
        subprocess.run(
            ["bd", *arguments],
            cwd=repo,
            env={**os.environ, "HOME": self.home, "XDG_CONFIG_HOME": self.home},
            check=True,
            capture_output=True,
        )

    def init_stealth_beads_project(self) -> str:
        repo = self.make_dir("project", git=True)
        self.run_bd(repo, "init", "--stealth", "--skip-hooks", "--skip-agents")
        return repo
