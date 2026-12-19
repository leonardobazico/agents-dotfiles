import json
import unittest
from pathlib import Path

from cli_test_support import (
    CliLaunchContract,
    CliWrapperTestCase,
    install_recording_cli,
)

SCRIPT = Path(__file__).resolve().parents[1] / "agy.py"


def without_settings(argv):
    assert argv[0] == "--settings", argv
    return argv[2:]


def denied_rules(argv):
    return json.loads(argv[1])["permissions"]["deny"]


def allowed_rules(argv):
    return json.loads(argv[1])["permissions"].get("allow", [])


class AgyCliTests(CliLaunchContract, CliWrapperTestCase):
    CLI = "agy"
    SCRIPT = SCRIPT

    def test_passes_multiline_prompt_as_argument_and_returns_exit_code(self):
        install_recording_cli(self.bin_dir, "agy", exit_code=3)
        prompt = (
            "Line 1 with $HOME and `backticks`\nLine 2 with 'quotes' and \"double\"\n"
        )

        result, recorded = self.run_recorded(["--add-dir", "/path/to/repo"], prompt)

        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(
            without_settings(recorded["argv"]),
            [
                "--disable-slash-commands",
                "--add-dir",
                "/path/to/repo",
                "--print",
                prompt.rstrip("\r\n"),
            ],
        )
        self.assertEqual(recorded["stdin"], "")
        self.assertEqual(recorded["env"]["GIT_CONFIG_GLOBAL"], "/dev/null")

    def test_runs_without_directories(self):
        install_recording_cli(self.bin_dir, "agy")

        _, recorded = self.run_recorded([], "Review this file.\n")

        self.assertEqual(
            without_settings(recorded["argv"]),
            ["--disable-slash-commands", "--print", "Review this file."],
        )

    def test_forwards_multiple_add_dir_flags_in_order(self):
        install_recording_cli(self.bin_dir, "agy")

        _, recorded = self.run_recorded(self.TWO_DIRECTORIES, "Review this file.")

        self.assertEqual(
            without_settings(recorded["argv"]),
            [
                "--disable-slash-commands",
                *self.TWO_DIRECTORIES,
                "--print",
                "Review this file.",
            ],
        )

    def test_denies_file_writes_and_mutating_commands_but_not_git_reads(self):
        install_recording_cli(self.bin_dir, "agy")

        _, recorded = self.run_recorded([], "Review this file.")

        denied = denied_rules(recorded["argv"])
        self.assertIn("write_file(*)", denied)
        self.assertIn("command(touch)", denied)
        self.assertIn("command(git push)", denied)
        self.assertNotIn("command(*)", denied)
        self.assertNotIn("command(git log)", denied)

    def test_allows_file_reads_because_headless_mode_cannot_prompt(self):
        install_recording_cli(self.bin_dir, "agy")

        _, recorded = self.run_recorded([], "Review this file.")

        self.assertEqual(allowed_rules(recorded["argv"]), ["read_file(*)"])


if __name__ == "__main__":
    unittest.main()
