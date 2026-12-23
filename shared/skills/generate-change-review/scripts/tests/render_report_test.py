import json
import subprocess
import sys
import unittest
from pathlib import Path

import support
from git_scope import TargetSpec, collect_changes
from render_report import SpecValidationError, build_report_payload, render_html

SCRIPTS_DIR = Path(__file__).resolve().parents[1]


class RenderReportTests(unittest.TestCase):
    def _make_sample_repo(self) -> Path:
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "payments", initial_branch="develop")
        support.write_and_commit(repo, {"config.toml": "timeout = 5\n"}, "init")
        support.run_git(repo, "checkout", "-q", "-b", "feat/retries")
        support.write_and_commit(
            repo,
            {
                "config.toml": "timeout = 10\n",
                "src/retry.py": 'HTML = "</script><img src=x>"\n',
                "tests/retry_test.py": "assert True\n",
            },
            "feat: add retry helper",
        )
        return repo

    def _valid_spec(self) -> dict:
        return {
            "title": "Retry helper review",
            "steps": [
                {
                    "id": "runtime",
                    "title": "Config and retry logic",
                    "shortTitle": "Runtime",
                    "why": "Updates timeout and adds retry helper.",
                    "lookFor": ["Check timeout default."],
                    "files": ["config.toml", "src/retry.py", "tests/retry_test.py"],
                }
            ],
            "verifications": [
                {
                    "id": "v-manual",
                    "tier": "must-run",
                    "stepId": "runtime",
                    "title": "Run live sandbox checkout",
                    "why": "Needs credentials outside sandbox.",
                    "who": "You",
                    "command": "pytest -m live",
                    "expected": "All live tests pass.",
                },
                {
                    "id": "v-unit",
                    "tier": "agent-verified",
                    "stepId": "runtime",
                    "title": "Unit tests",
                    "why": "Covers retry logic.",
                    "who": "Agent",
                    "command": "pytest tests/retry_test.py",
                    "expected": "1 passed",
                    "observed": "1 passed in 0.02s",
                },
            ],
        }

    def test_renders_self_contained_html_and_escapes_title_and_script_tags(self):
        repo = self._make_sample_repo()
        changes = collect_changes(repo, TargetSpec(mode="range", rev="develop..HEAD"))
        spec = self._valid_spec()
        spec["title"] = 'Review <a&b> "__REVIEW_DATA_JSON__"'
        payload = build_report_payload(changes, spec, regenerate_cmd="cmd")
        html_out = render_html(payload)

        self.assertIn(
            "<title>Review &lt;a&amp;b&gt; &quot;__REVIEW_DATA_JSON__&quot;</title>",
            html_out,
        )
        self.assertNotIn('"</script>', html_out)
        self.assertIn(r"\u003c/script\u003e", html_out)
        self.assertEqual(payload["meta"]["filesChanged"], 3)

    def test_rejects_missing_file_from_steps(self):
        repo = self._make_sample_repo()
        changes = collect_changes(repo, TargetSpec(mode="range", rev="develop..HEAD"))
        spec = self._valid_spec()
        spec["steps"][0]["files"] = ["config.toml", "src/retry.py"]

        with self.assertRaises(SpecValidationError) as ctx:
            build_report_payload(changes, spec, regenerate_cmd="cmd")
        self.assertIn("tests/retry_test.py", str(ctx.exception))

    def test_rejects_duplicate_file_across_steps(self):
        repo = self._make_sample_repo()
        changes = collect_changes(repo, TargetSpec(mode="range", rev="develop..HEAD"))
        spec = self._valid_spec()
        spec["steps"] = [
            {
                "id": "s1",
                "title": "Step 1",
                "shortTitle": "S1",
                "why": "x",
                "lookFor": ["y"],
                "files": ["config.toml", "src/retry.py"],
            },
            {
                "id": "s2",
                "title": "Step 2",
                "shortTitle": "S2",
                "why": "x",
                "lookFor": ["y"],
                "files": ["src/retry.py", "tests/retry_test.py"],
            },
        ]

        with self.assertRaises(SpecValidationError) as ctx:
            build_report_payload(changes, spec, regenerate_cmd="cmd")
        self.assertIn("src/retry.py", str(ctx.exception))

    def test_rejects_agent_verified_check_without_observed_output(self):
        repo = self._make_sample_repo()
        changes = collect_changes(repo, TargetSpec(mode="range", rev="develop..HEAD"))
        spec = self._valid_spec()
        spec["verifications"][1]["observed"] = ""

        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, spec, regenerate_cmd="cmd")

    def test_cli_end_to_end_writes_non_tracked_report_and_keeps_git_clean(self):
        repo = self._make_sample_repo()
        scratch = support.make_temp_dir(self)
        spec_path = scratch / "spec.json"
        spec_path.write_text(json.dumps(self._valid_spec()), encoding="utf-8")
        status_before = support.run_git(repo, "status", "--porcelain=v1")

        inspect_out = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "inspect_changes.py"),
                "--repo",
                str(repo),
                "--range",
                "develop..HEAD",
            ],
            env=support.git_env(),
            capture_output=True,
            text=True,
            check=True,
        )
        inv = json.loads(inspect_out.stdout)
        self.assertEqual(inv["meta"]["filesChanged"], 3)

        render_out = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "render_report.py"),
                "--repo",
                str(repo),
                "--range",
                "develop..HEAD",
                "--spec",
                str(spec_path),
                "--temp-root",
                str(scratch / "out"),
            ],
            env=support.git_env(),
            capture_output=True,
            text=True,
            check=True,
        )
        result = json.loads(render_out.stdout)
        out_file = Path(result["outputPath"])
        self.assertTrue(out_file.exists())
        self.assertFalse(out_file.is_relative_to(repo))
        self.assertEqual(
            status_before, support.run_git(repo, "status", "--porcelain=v1")
        )


if __name__ == "__main__":
    unittest.main()
