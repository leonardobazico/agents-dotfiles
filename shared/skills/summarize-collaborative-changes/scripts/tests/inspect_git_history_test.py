import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "inspect_git_history.py"


class InspectGitHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.repository = Path(self.temporary_directory.name)
        self.run_git("init", "--quiet")
        self.run_git("config", "user.name", "Example Author")
        self.run_git("config", "user.email", "example@example.invalid")
        self.first_commit = self.commit("initial", "first.txt", "first line\n")

    def run_git(self, *arguments):
        return subprocess.run(
            ["git", *arguments],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit(self, subject, filename, content):
        (self.repository / filename).write_text(content, encoding="utf-8")
        self.run_git("add", filename)
        self.run_git("commit", "--quiet", "-m", subject)
        return self.run_git("rev-parse", "HEAD")

    def run_script(self, *arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            cwd=self.repository,
            capture_output=True,
            text=True,
        )

    def test_scope_commit_prints_message_and_patch(self):
        commit = self.commit(
            "protect instructions", "instructions.txt", "keep user text\n"
        )

        result = self.run_script("--scope", commit)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("protect instructions", result.stdout)
        self.assertIn("keep user text", result.stdout)

    def test_scope_range_prints_changes_in_range(self):
        second_commit = self.commit("add second file", "second.txt", "second line\n")

        result = self.run_script("--scope", f"{self.first_commit}..{second_commit}")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("add second file", result.stdout)
        self.assertIn("second line", result.stdout)
        self.assertNotIn("initial", result.stdout)

    def test_search_finds_matching_commit_message(self):
        self.commit("protect user instructions", "instructions.txt", "safe\n")

        result = self.run_script("--search", "instructions")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("protect user instructions", result.stdout)

    def test_invalid_scope_returns_actionable_error(self):
        result = self.run_script("--scope", "missing-commit")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing-commit", result.stderr)


if __name__ == "__main__":
    unittest.main()
