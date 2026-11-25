import subprocess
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

    def commit(self, subject, filename, content, *trailers):
        (self.repository / filename).write_text(content, encoding="utf-8")
        self.run_git("add", filename)
        trailer_options = [option for t in trailers for option in ("--trailer", t)]
        self.run_git("commit", "--quiet", "-m", subject, *trailer_options)
        return self.run_git("rev-parse", "HEAD")

    def run_script(self, *arguments):
        return subprocess.run(
            [str(SCRIPT), *arguments],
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

    def test_scope_commit_prints_co_author_trailer(self):
        commit = self.commit(
            "pair on instructions",
            "instructions.txt",
            "shared work\n",
            "Co-authored-by: Example Pair <pair@example.invalid>",
        )

        result = self.run_script("--scope", commit)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Co-authored-by: Example Pair", result.stdout)

    def test_scope_option_is_rejected(self):
        result = self.run_script("--scope=--output=leak.txt")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not an option", result.stderr)
        self.assertFalse((self.repository / "leak.txt").exists())

    def test_scope_range_prints_messages_and_stats_without_patch(self):
        second_commit = self.commit("add second file", "second.txt", "second line\n")

        result = self.run_script("--scope", f"{self.first_commit}..{second_commit}")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("add second file", result.stdout)
        self.assertIn("second.txt", result.stdout)
        self.assertNotIn("second line", result.stdout)
        self.assertNotIn("initial", result.stdout)

    def test_scope_range_with_patch_prints_changes(self):
        second_commit = self.commit("add second file", "second.txt", "second line\n")

        result = self.run_script(
            "--scope", f"{self.first_commit}..{second_commit}", "--patch"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("second line", result.stdout)

    def test_scope_empty_range_returns_error(self):
        result = self.run_script("--scope", "HEAD..HEAD")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no commits found in scope: HEAD..HEAD", result.stderr)

    def test_search_finds_matching_commit_message(self):
        self.commit("protect user instructions", "instructions.txt", "safe\n")

        result = self.run_script("--search", "instructions")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("protect user instructions", result.stdout)

    def test_search_matches_commit_containing_every_term_in_any_order(self):
        self.commit("keep setup from editing user instructions", "setup.txt", "x\n")

        result = self.run_script("--search", "instructions", "setup")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("keep setup from editing user instructions", result.stdout)

    def test_search_skips_commit_missing_one_term(self):
        self.commit("keep setup quiet", "setup.txt", "x\n")

        result = self.run_script("--search", "setup", "instructions")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No commits matched", result.stdout)

    def test_invalid_scope_returns_actionable_error(self):
        result = self.run_script("--scope", "missing-commit")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("'missing-commit' is not a commit", result.stderr)


if __name__ == "__main__":
    unittest.main()
