import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[3]
BEADS_BIN = REPO / "tools/beads/bin"
REAL_BD = shutil.which("bd")
STEALTH_INIT = ["bd", "init", "--stealth", "--skip-hooks", "--skip-agents"]
SHARED_INIT = ["bd", "init", "--skip-hooks", "--skip-agents"]
os.environ["BD_DISABLE_METRICS"] = "1"
GIT_CONFIG = """\
[user]
\tname = Test User
\temail = test@example.com
[init]
\tdefaultBranch = main
[protocol "file"]
\tallow = always
"""


class Sandbox:
    """Real git and bd in a temp dir, with a home of their own."""

    def __init__(self, test: unittest.TestCase | type[unittest.TestCase]):
        temporary = tempfile.TemporaryDirectory()
        add_cleanup = (
            test.addClassCleanup if isinstance(test, type) else test.addCleanup
        )
        add_cleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        git_config = self.home / "gitconfig"
        git_config.write_text(GIT_CONFIG)
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "GIT_CONFIG_GLOBAL": str(git_config),
        }

    def run(self, command: list[str], cwd: pathlib.Path, **extra_env: str):
        return subprocess.run(
            command,
            cwd=cwd,
            env={**self.env, **extra_env},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )

    def output(self, command: list[str], cwd: pathlib.Path) -> str:
        result = self.run(command, cwd)
        if result.returncode != 0:
            raise AssertionError(f"{command} failed: {result.stdout}{result.stderr}")
        return result.stdout

    def make_repo(self, name: str) -> pathlib.Path:
        repo = self.root / name
        repo.mkdir(parents=True)
        self.output(["git", "init", "-q"], repo)
        (repo / "README.md").write_text("readme\n")
        self.output(["git", "add", "README.md"], repo)
        self.output(["git", "commit", "-qm", "chore: start"], repo)
        return repo

    def git_status(self, repo: pathlib.Path) -> str:
        return self.output(["git", "status", "--porcelain"], repo)

    def create_issue(self, repo: pathlib.Path, *arguments: str) -> str:
        command = ["bd", "create", "a task", "--silent", *arguments]
        return self.output(command, repo).strip()
