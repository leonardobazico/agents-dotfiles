import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def fake_cli_environment(bin_dir, overrides=None):
    return {
        **os.environ,
        **(overrides or {}),
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
    }


def run_script(script, env, arguments, prompt, cwd=None):
    return subprocess.run(
        [sys.executable, str(script), *arguments],
        input=prompt,
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        timeout=5,
    )


def install_recording_cli(bin_dir, name, exit_code=0):
    cli = bin_dir / name
    cli.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "print(json.dumps({\n"
        "    'argv': sys.argv[1:],\n"
        "    'stdin': sys.stdin.read(),\n"
        "    'cwd': os.getcwd(),\n"
        "    'env': dict(os.environ),\n"
        "}))\n"
        f"raise SystemExit({exit_code})\n",
        encoding="utf-8",
    )
    cli.chmod(cli.stat().st_mode | stat.S_IXUSR)


class CliWrapperTestCase(unittest.TestCase):
    SCRIPT: Path
    TWO_DIRECTORIES = ["--add-dir", "/repo/one", "--add-dir", "/repo/two"]

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.bin_dir = Path(temporary_directory.name)
        self.environment = {}

    def run_script(self, arguments, prompt):
        env = fake_cli_environment(self.bin_dir, self.environment)
        return run_script(self.SCRIPT, env, arguments, prompt)

    def run_recorded(self, arguments, prompt):
        result = self.run_script(arguments, prompt)
        return result, json.loads(result.stdout)


class CliLaunchContract:
    SCRIPT: Path
    CLI: str

    def isolated_bin_dir(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        return Path(temporary_directory.name)

    def run_with_only(self, bin_dir, prompt="Review this."):
        env = {"PATH": str(bin_dir), "HOME": str(bin_dir)}
        return run_script(self.SCRIPT, env, [], prompt)

    def test_rejects_empty_prompt_as_usage_error(self):
        bin_dir = self.isolated_bin_dir()
        install_recording_cli(bin_dir, self.CLI)

        result = self.run_with_only(bin_dir, "  \n")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("empty prompt", result.stderr)

    def test_reports_missing_cli_as_not_found(self):
        result = self.run_with_only(self.isolated_bin_dir())

        self.assertEqual(result.returncode, 127)
        self.assertIn(f"could not run {self.CLI}", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_reports_unexecutable_cli_as_cannot_execute(self):
        bin_dir = self.isolated_bin_dir()
        (bin_dir / self.CLI).write_text("not a program\n", encoding="utf-8")

        result = self.run_with_only(bin_dir)

        self.assertEqual(result.returncode, 126)
        self.assertIn(f"could not run {self.CLI}", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_reports_cli_killed_by_signal_as_128_plus_signal(self):
        bin_dir = self.isolated_bin_dir()
        cli = bin_dir / self.CLI
        cli.write_text(
            f"#!{sys.executable}\n"
            "import os, signal\n"
            "os.kill(os.getpid(), signal.SIGTERM)\n",
            encoding="utf-8",
        )
        cli.chmod(cli.stat().st_mode | stat.S_IXUSR)

        result = self.run_with_only(bin_dir)

        self.assertEqual(result.returncode, 128 + signal.SIGTERM)
