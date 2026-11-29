import json
import unittest
from pathlib import Path

from cli_test_support import (
    CliLaunchContract,
    CliWrapperTestCase,
    install_recording_cli,
)

SCRIPT = Path(__file__).resolve().parents[1] / "copilot.py"


class CopilotCliTests(CliLaunchContract, CliWrapperTestCase):
    CLI = "copilot"
    SCRIPT = SCRIPT

    def setUp(self):
        super().setUp()
        self.copilot_home = self.bin_dir / "copilot-home"
        self.copilot_home.mkdir()
        self.environment["COPILOT_HOME"] = str(self.copilot_home)

    def save_approved_commands(self, *command_identifiers):
        approvals = [
            {"kind": "commands", "commandIdentifiers": [identifier]}
            for identifier in command_identifiers
        ]
        (self.copilot_home / "permissions-config.json").write_text(
            json.dumps({"locations": {"/repo": {"tool_approvals": approvals}}}),
            encoding="utf-8",
        )

    def test_passes_multiline_prompt_as_argument_with_read_and_shell_tools(self):
        install_recording_cli(self.bin_dir, "copilot", exit_code=3)
        prompt = (
            "Line 1 with $HOME and `backticks`\nLine 2 with 'quotes' and \"double\"\n"
        )

        result, recorded = self.run_recorded(self.TWO_DIRECTORIES, prompt)

        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(
            [arg for arg in recorded["argv"] if not arg.startswith("--deny-tool=")],
            [
                "--prompt",
                prompt.rstrip("\r\n"),
                "--model",
                "gpt-6-luna",
                "--available-tools=grep,glob,view,bash",
                "--disable-builtin-mcps",
                "--add-dir",
                "/repo/one",
                "--add-dir",
                "/repo/two",
                "--silent",
            ],
        )
        self.assertEqual(recorded["stdin"], "")

    def test_denies_file_writes_and_mutating_git_subcommands(self):
        install_recording_cli(self.bin_dir, "copilot")

        _, recorded = self.run_recorded([], "Review this.")

        self.assertIn("--deny-tool=write", recorded["argv"])
        self.assertIn("--deny-tool=shell(git push)", recorded["argv"])
        self.assertIn("--deny-tool=shell(git commit)", recorded["argv"])
        self.assertNotIn("--deny-tool=shell(git log)", recorded["argv"])

    def test_denies_commands_the_user_saved_as_approved(self):
        install_recording_cli(self.bin_dir, "copilot")
        self.save_approved_commands("habit-hooks", "pre-commit")

        _, recorded = self.run_recorded([], "Review this.")

        self.assertIn("--deny-tool=shell(habit-hooks)", recorded["argv"])
        self.assertIn("--deny-tool=shell(pre-commit)", recorded["argv"])


if __name__ == "__main__":
    unittest.main()
