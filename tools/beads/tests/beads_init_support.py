import json
import pathlib
import subprocess
import sys
import unittest

from beads_test_support import BEADS_BIN, Sandbox

BEADS_INIT = BEADS_BIN / "beads-init"
LOCAL_SETTINGS = pathlib.Path(".claude/settings.local.json")
MEMORY_OFF = {"autoMemoryEnabled": False}


class BeadsInitTestCase(unittest.TestCase):
    def setUp(self):
        self.sandbox = Sandbox(self)
        self.repo = self.sandbox.make_repo("project")

    def run_init(
        self, *args: str, cwd: pathlib.Path | None = None, path: str | None = None
    ) -> subprocess.CompletedProcess:
        extra_env = {} if path is None else {"PATH": path}
        command = [sys.executable, str(BEADS_INIT), *args]
        return self.sandbox.run(command, cwd or self.repo, **extra_env)

    def assert_succeeds(self, result: subprocess.CompletedProcess):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def local_settings(self, repo: pathlib.Path | None = None) -> dict:
        return json.loads(((repo or self.repo) / LOCAL_SETTINGS).read_text())

    def write_local_settings(self, text: str):
        path = self.repo / LOCAL_SETTINGS
        path.parent.mkdir()
        path.write_text(text)

    def git(self, *args: str, cwd: pathlib.Path | None = None) -> str:
        return self.sandbox.output(["git", *args], cwd or self.repo)

    def git_status(self, repo: pathlib.Path | None = None) -> str:
        return self.sandbox.git_status(repo or self.repo)
