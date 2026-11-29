import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cli_test_support import CliLaunchContract, fake_cli_environment, run_script

SCRIPT = Path(__file__).resolve().parents[1] / "opencode.py"


class OpenCodeCliTests(CliLaunchContract, unittest.TestCase):
    CLI = "opencode"
    SCRIPT = SCRIPT

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.bin_dir = Path(self.temporary_directory.name) / "bin"
        self.bin_dir.mkdir()
        self.opencode = self.bin_dir / "opencode"

    def install_fake_opencode(self, exit_code=0):
        self.opencode.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            "print(json.dumps({\n"
            "    'argv': sys.argv[1:],\n"
            "    'cwd': os.getcwd(),\n"
            "    'stdin': sys.stdin.read(),\n"
            "    'config': os.environ.get('OPENCODE_CONFIG_CONTENT'),\n"
            "    'project_config_disabled': os.environ.get(\n"
            "        'OPENCODE_DISABLE_PROJECT_CONFIG'\n"
            "    ),\n"
            "}))\n"
            f"raise SystemExit({exit_code})\n",
            encoding="utf-8",
        )
        self.opencode.chmod(self.opencode.stat().st_mode | stat.S_IXUSR)

    def run_script(self, arguments, prompt, cwd=None):
        env = fake_cli_environment(self.bin_dir)
        return run_script(SCRIPT, env, arguments, prompt, cwd)

    def test_runs_review_agent_with_prompt_and_workspace_directory(self):
        self.install_fake_opencode(exit_code=3)
        workspace = Path(self.temporary_directory.name) / "workspace"
        workspace.mkdir()
        prompt = "Review $HOME and `backticks`.\nAlso keep 'quotes'.\n"

        result = self.run_script(["--add-dir", str(workspace)], prompt)

        self.assertEqual(result.returncode, 3, result.stderr)
        recorded = json.loads(result.stdout)
        self.assertEqual(
            recorded["argv"],
            [
                "run",
                "--standalone",
                "--model",
                "github-copilot/gpt-6-luna",
                "--agent",
                "review",
                "--",
                prompt.rstrip("\r\n"),
            ],
        )
        self.assertEqual(recorded["cwd"], str(workspace.resolve()))
        self.assertEqual(recorded["stdin"], "")

    def test_review_agent_only_reads_files_and_git_history(self):
        self.install_fake_opencode()

        result = self.run_script([], "Review this.")

        recorded = json.loads(result.stdout)
        permission = json.loads(recorded["config"])["agent"]["review"]["permission"]
        self.assertEqual(recorded["project_config_disabled"], "1")
        self.assertEqual(permission["*"], "ask")
        self.assertEqual(permission["read"], "allow")
        self.assertEqual(permission["shell"]["*"], "ask")
        self.assertEqual(permission["shell"]["git log *"], "allow")
        self.assertEqual(permission["shell"]["rtk git log *"], "allow")
        self.assertEqual(permission["shell"]["* --output*"], "deny")

    def test_passes_leading_dash_prompt_after_end_of_options(self):
        self.install_fake_opencode()

        result = self.run_script([], "-h")

        self.assertEqual(json.loads(result.stdout)["argv"][-2:], ["--", "-h"])

    def test_rejects_multiple_workspace_directories(self):
        self.install_fake_opencode()

        result = self.run_script(
            ["--add-dir", "/repo/one", "--add-dir", "/repo/two"], "Review this."
        )

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("at most one --add-dir", result.stderr)

    def test_rejects_workspace_that_is_not_a_directory(self):
        self.install_fake_opencode()
        missing = Path(self.temporary_directory.name) / "missing"

        result = self.run_script(["--add-dir", str(missing)], "Review this.")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn(f"workspace is not a directory: {missing}", result.stderr)

    def test_rejects_bad_workspace_before_reading_stdin(self):
        self.install_fake_opencode()
        missing = Path(self.temporary_directory.name) / "missing"

        with subprocess.Popen(
            [sys.executable, str(SCRIPT), "--add-dir", str(missing)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=fake_cli_environment(self.bin_dir),
        ) as process:
            returncode = process.wait(timeout=5)

        self.assertEqual(returncode, 2)


if __name__ == "__main__":
    unittest.main()
