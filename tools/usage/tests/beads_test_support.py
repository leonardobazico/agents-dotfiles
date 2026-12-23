import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

MACHINE = "8d0c8a9e-4f3e-4b7a-9d55-0c1f2a3b4c5d"


@unittest.skipUnless(shutil.which("bd"), "bd not installed")
class RealBeadsTestCase(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        root = Path(temporary_directory.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        (root / "home").mkdir()
        self.isolate_environment(root / "home")
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.bd("init", "--stealth", "--skip-hooks", "--skip-agents")

    def isolate_environment(self, home: Path) -> None:
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        for name in [name for name in os.environ if name.startswith("BEADS_")]:
            del os.environ[name]
        os.environ["HOME"] = str(home)
        os.environ["BD_DISABLE_METRICS"] = "1"

    def bd(self, *arguments: str) -> str:
        result = subprocess.run(
            ["bd", *arguments],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout
