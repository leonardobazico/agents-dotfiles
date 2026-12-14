import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401
from support import (
    git_environment,
    make_claude_memory_dir,
    make_repo,
    make_temporary_directory,
)

SCRIPT = Path(__file__).resolve().parents[1] / "discover.py"


class DiscoverTests(unittest.TestCase):
    def setUp(self):
        self.home = make_temporary_directory(self)
        self.repo = make_repo(self.home / "proj")

    def run_discover(
        self, *args: str, cwd: Path | None = None
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--home", str(self.home), *args],
            cwd=cwd or self.home,
            env=git_environment(),
            capture_output=True,
            text=True,
        )

    def discover(self, *args: str, cwd: Path | None = None) -> list[dict]:
        result = self.run_discover(*args, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def add_memory(self, repo: Path, name: str) -> Path:
        path = make_claude_memory_dir(self.home, repo) / name
        path.write_text("Body text.\n")
        return path

    def test_discovers_only_this_repos_memories(self):
        source = self.add_memory(self.repo, "note.md")
        self.add_memory(make_repo(self.home / "proj-two"), "other.md")

        entries = self.discover("--repo", str(self.repo))

        expected = {
            "id": "note.md",
            "source_path": str(source),
            "metadata": {},
            "text": "Body text.\n",
        }
        self.assertEqual(entries, [expected])

    def test_discovers_this_repo_from_a_subdirectory(self):
        self.add_memory(self.repo, "note.md")
        nested = self.repo / "src" / "app"
        nested.mkdir(parents=True)

        from_repo_flag = self.discover("--repo", str(nested))
        from_current_directory = self.discover(cwd=nested)

        self.assertEqual([entry["id"] for entry in from_repo_flag], ["note.md"])
        self.assertEqual(from_current_directory, from_repo_flag)

    def test_repo_without_native_memory_yields_an_empty_list(self):
        self.assertEqual(self.discover("--repo", str(self.repo)), [])

    def test_outside_a_git_repo_fails_with_a_reason(self):
        result = self.run_discover("--repo", str(self.home))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("not a git repository", result.stderr)

    def test_relative_home_is_resolved(self):
        source = self.add_memory(self.repo, "note.md")
        relative_home = os.path.relpath(self.home, self.repo)

        entries = self.discover("--home", relative_home, cwd=self.repo)

        self.assertEqual(entries[0]["source_path"], str(source))


if __name__ == "__main__":
    unittest.main()
