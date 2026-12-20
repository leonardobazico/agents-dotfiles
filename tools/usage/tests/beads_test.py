import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
beads = importlib.import_module("usage_log.beads")

MACHINE = "8d0c8a9e-4f3e-4b7a-9d55-0c1f2a3b4c5d"


class NullBeadsCliTests(unittest.TestCase):
    def test_label_for_unmapped_machine_is_the_uuid(self):
        self.assertEqual(beads.BeadsCli.create_null().label_for(MACHINE), MACHINE)

    def test_label_for_mapped_machine(self):
        cli = beads.BeadsCli.create_null({MACHINE: "b"})

        self.assertEqual(cli.label_for(MACHINE), "b")


@unittest.skipUnless(shutil.which("bd"), "bd not installed")
class RealBeadsCliTests(unittest.TestCase):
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
        self.cli = beads.BeadsCli.create(self.repo)

    def isolate_environment(self, home: Path) -> None:
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        for name in [name for name in os.environ if name.startswith("BEADS_")]:
            del os.environ[name]
        os.environ["HOME"] = str(home)

    def bd(self, *arguments: str) -> str:
        result = subprocess.run(
            ["bd", *arguments],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout

    def test_label_for_reads_the_machine_labels_memory(self):
        self.assertEqual(self.cli.label_for(MACHINE), MACHINE)

        self.bd("remember", "--key", "machine-labels", json.dumps({MACHINE: "c"}))

        self.assertEqual(self.cli.label_for(MACHINE), "c")

    def test_label_for_a_repo_without_a_beads_store_is_the_uuid(self):
        repo_without_store = self.repo.parent / "unjoined"
        repo_without_store.mkdir()

        label = beads.BeadsCli.create(repo_without_store).label_for(MACHINE)

        self.assertEqual(label, MACHINE)

    def test_record_summary_creates_a_labeled_chore(self):
        self.cli.record_summary("Usage summary c", "| agent | sessions |\n")

        [issue] = json.loads(self.bd("list", "--label", "usage-summary", "--json"))
        self.assertEqual(issue["title"], "Usage summary c")
        self.assertEqual(issue["issue_type"], "chore")
        self.assertEqual(issue["description"], "| agent | sessions |\n")

    def test_push_runs_the_beads_push_target(self):
        (self.repo / "Makefile").write_text("beads-push:\n\t@touch pushed\n")

        self.cli.push()

        self.assertTrue((self.repo / "pushed").exists())


if __name__ == "__main__":
    unittest.main()
