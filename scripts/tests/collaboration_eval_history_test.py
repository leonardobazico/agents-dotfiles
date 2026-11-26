import re
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = REPO_ROOT / "shared/skills/summarize-collaborative-changes/evals"
COMMIT_TOKEN = re.compile(r"\b[0-9a-fA-F]{7,40}\b")


class CollaborationEvalHistoryTests(unittest.TestCase):
    def test_cited_commits_are_ancestors_of_the_pinned_revision(self):
        revision = (EVALS_DIR / "history-revision").read_text().strip()
        patterns = ("*/prompt.md", "*/case.yaml", "*/graders/*.md")
        commits = {
            token
            for pattern in patterns
            for path in EVALS_DIR.glob(pattern)
            for token in COMMIT_TOKEN.findall(path.read_text())
        }
        self.assertTrue({"00caf76", "2c3c639e", "5441ed4", "f15df47"} <= commits)
        for commit in sorted(commits):
            with self.subTest(commit=commit):
                status = subprocess.run(
                    ["git", "merge-base", "--is-ancestor", commit, revision],
                    cwd=REPO_ROOT,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(status.returncode, 0, f"{commit}: {status.stderr}")
