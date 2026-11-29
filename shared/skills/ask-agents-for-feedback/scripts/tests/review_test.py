import re
import subprocess
import sys
import unittest
from pathlib import Path

from cli_test_support import (
    CliWrapperTestCase,
    fake_cli_environment,
    install_recording_cli,
    run_script,
)

SCRIPT = Path(__file__).resolve().parents[1] / "review.py"
SKILL_DIRECTORY = SCRIPT.parents[1]


class ReviewDispatchTests(CliWrapperTestCase):
    SCRIPT = SCRIPT

    def setUp(self):
        super().setUp()
        copilot_home = self.bin_dir / "copilot-home"
        copilot_home.mkdir()
        self.environment["COPILOT_HOME"] = str(copilot_home)

    def test_fills_template_fields_and_pipes_prompt_to_codex(self):
        install_recording_cli(self.bin_dir, "codex")
        arguments = ["codex", "--artifact", "git diff abc", "--type", "CODE"]
        arguments += ["--path", "a", "--path", "b", "--focus", "f", "--constraint", "c"]

        _, recorded = self.run_recorded(arguments, "")

        self.assertIn("Review this CODE.", recorded["stdin"])
        self.assertIn("Artifact: `git diff abc`", recorded["stdin"])
        self.assertIn("- a\n- b", recorded["stdin"])
        self.assertIn("- f", recorded["stdin"])
        self.assertIn("- c", recorded["stdin"])

    def test_uses_default_text_for_empty_lists(self):
        install_recording_cli(self.bin_dir, "claude")

        _, recorded = self.run_recorded(
            ["claude", "--artifact", "x", "--type", "PLAN"], ""
        )

        self.assertIn("No specific paths — explore as needed.", recorded["stdin"])
        self.assertIn(
            "No specific focus areas — review holistically.", recorded["stdin"]
        )
        self.assertIn("No additional constraints.", recorded["stdin"])

    def test_passes_prompt_as_argument_to_copilot(self):
        install_recording_cli(self.bin_dir, "copilot")

        _, recorded = self.run_recorded(
            ["copilot", "--artifact", "README.md", "--type", "DOCUMENT"], ""
        )

        prompt = recorded["argv"][recorded["argv"].index("--prompt") + 1]
        self.assertTrue(prompt.startswith("Review this DOCUMENT."), prompt)

    def test_passes_prompt_as_argument_to_agy(self):
        install_recording_cli(self.bin_dir, "agy")

        _, recorded = self.run_recorded(
            ["agy", "--artifact", "README.md", "--type", "DOCUMENT"], ""
        )

        prompt = recorded["argv"][recorded["argv"].index("--print") + 1]
        self.assertTrue(prompt.startswith("Review this DOCUMENT."), prompt)

    def test_runs_opencode_in_workspace_directory(self):
        install_recording_cli(self.bin_dir, "opencode")
        workspace = self.bin_dir / "workspace"
        workspace.mkdir()
        arguments = ["opencode", "--artifact", "x", "--type", "CODE"]

        _, recorded = self.run_recorded([*arguments, "--add-dir", str(workspace)], "")

        self.assertEqual(recorded["cwd"], str(workspace.resolve()))
        self.assertTrue(recorded["argv"][-1].startswith("Review this CODE."))

    def test_fills_every_template_placeholder(self):
        install_recording_cli(self.bin_dir, "claude")
        arguments = ["claude", "--artifact", "x", "--type", "CODE"]
        arguments += ["--path", "a", "--focus", "f", "--constraint", "c"]

        _, recorded = self.run_recorded(arguments, "")

        self.assertIsNone(re.search(r"<[A-Z_]+>", recorded["stdin"]))

    def test_rejects_blank_artifact(self):
        install_recording_cli(self.bin_dir, "claude")

        result = self.run_script(["claude", "--artifact", "  ", "--type", "CODE"], "")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("--artifact", result.stderr)

    def test_forwards_add_dirs_to_agent(self):
        install_recording_cli(self.bin_dir, "claude")
        arguments = ["claude", "--artifact", "x", "--type", "CODE"]

        _, recorded = self.run_recorded([*arguments, *self.TWO_DIRECTORIES], "")

        add_dir_start = recorded["argv"].index("--add-dir")
        self.assertEqual(
            recorded["argv"][add_dir_start : add_dir_start + 4], self.TWO_DIRECTORIES
        )

    def test_keeps_placeholder_text_in_fields_literal(self):
        install_recording_cli(self.bin_dir, "claude")

        _, recorded = self.run_recorded(
            ["claude", "--artifact", "<CONSTRAINTS>", "--type", "CODE"], ""
        )

        self.assertIn("Artifact: `<CONSTRAINTS>`", recorded["stdin"])

    def test_rejects_second_workspace_for_opencode(self):
        install_recording_cli(self.bin_dir, "opencode")
        arguments = ["opencode", "--artifact", "x", "--type", "CODE"]

        result = self.run_script([*arguments, *self.TWO_DIRECTORIES], "")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("at most one --add-dir", result.stderr)

    def test_rejects_unknown_agent(self):
        result = self.run_script(["gemini", "--artifact", "x", "--type", "CODE"], "")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("invalid choice: 'gemini'", result.stderr)

    def test_requires_type(self):
        install_recording_cli(self.bin_dir, "claude")

        result = self.run_script(["claude", "--artifact", "x"], "")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("the following arguments are required: --type", result.stderr)

    def test_reports_missing_agent_cli_as_not_found(self):
        env = {"PATH": str(self.bin_dir), "HOME": str(self.bin_dir)}
        arguments = ["codex", "--artifact", "x", "--type", "CODE"]

        result = run_script(SCRIPT, env, arguments, "")

        self.assertEqual(result.returncode, 127)
        self.assertNotIn("Traceback", result.stderr)

    def test_does_not_read_stdin(self):
        install_recording_cli(self.bin_dir, "codex")
        env = fake_cli_environment(self.bin_dir, self.environment)
        arguments = ["codex", "--artifact", "x", "--type", "CODE"]

        with subprocess.Popen(
            [sys.executable, str(SCRIPT), *arguments],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            env=env,
        ) as process:
            returncode = process.wait(timeout=5)

        self.assertEqual(returncode, 0)

    def test_runs_from_stowed_symlink(self):
        install_recording_cli(self.bin_dir, "claude", exit_code=5)
        stowed_skill = self.bin_dir / "skills" / SKILL_DIRECTORY.name
        stowed_skill.parent.mkdir()
        stowed_skill.symlink_to(SKILL_DIRECTORY)
        env = fake_cli_environment(self.bin_dir, self.environment)
        arguments = ["claude", "--artifact", "x", "--type", "CODE"]

        result = run_script(stowed_skill / "scripts" / "review.py", env, arguments, "")

        self.assertEqual(result.returncode, 5, result.stderr)


if __name__ == "__main__":
    unittest.main()
