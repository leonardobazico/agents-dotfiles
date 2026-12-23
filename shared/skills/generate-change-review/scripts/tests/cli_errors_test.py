import subprocess
import sys
import unittest
from pathlib import Path

import support

SCRIPTS_DIR = Path(__file__).resolve().parents[1]


class CliErrorTests(unittest.TestCase):
    def _run(self, script: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / script), *args],
            env=support.git_env(),
            capture_output=True,
            text=True,
        )

    def test_render_report_reports_malformed_json_and_bad_range_without_traceback(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "app", initial_branch="develop")
        support.write_and_commit(repo, {"a.py": "1\n"}, "init")
        support.write_and_commit(repo, {"a.py": "2\n"}, "edit")
        bad_spec = root / "bad.json"
        bad_spec.write_text("{not json", encoding="utf-8")

        bad_json = self._run(
            "render_report.py",
            "--repo",
            str(repo),
            "--range",
            "HEAD~1..HEAD",
            "--spec",
            str(bad_spec),
        )
        bad_rev = self._run(
            "render_report.py",
            "--repo",
            str(repo),
            "--range",
            "no-such-ref..HEAD",
            "--spec",
            str(bad_spec),
        )

        self.assertEqual(bad_json.returncode, 2)
        self.assertIn("render_report:", bad_json.stderr)
        self.assertNotIn("Traceback", bad_json.stderr)
        self.assertEqual(bad_rev.returncode, 2)
        self.assertIn("render_report:", bad_rev.stderr)
        self.assertNotIn("Traceback", bad_rev.stderr)

    def test_inspect_changes_reports_bad_range_without_traceback(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "app", initial_branch="develop")
        support.write_and_commit(repo, {"a.py": "1\n"}, "init")

        res = self._run(
            "inspect_changes.py", "--repo", str(repo), "--range", "missing..HEAD"
        )

        self.assertEqual(res.returncode, 1)
        self.assertIn("inspect_changes:", res.stderr)
        self.assertNotIn("Traceback", res.stderr)


if __name__ == "__main__":
    unittest.main()
