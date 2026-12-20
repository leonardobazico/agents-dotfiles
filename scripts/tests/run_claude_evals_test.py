import contextlib
import importlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
runner = importlib.import_module("run_claude_evals")

SKILL_DIR = "shared/skills/summarize-collaborative-changes"
PINNED_FLAGS = ["--no-publish", "--allow-tools", "Bash", "--scaffold"]


def run_main(arguments, exit_code=0):
    command = runner.EvalCommand.create_null(exit_code)
    with contextlib.redirect_stdout(io.StringIO()):
        status = runner.main(arguments, command)
    return status, command.track_commands()


class RunClaudeEvalsTests(unittest.TestCase):
    def test_runs_every_case_on_sonnet_with_the_pinned_flags(self):
        _, commands = run_main([SKILL_DIR])

        self.assertEqual(
            commands,
            [
                ["claude", "plugin", "eval", SKILL_DIR]
                + PINNED_FLAGS
                + ["--model", "sonnet"]
            ],
        )

    def test_forwards_case_runs_threshold_and_json(self):
        _, commands = run_main(
            [
                SKILL_DIR,
                "--case",
                "solo-commit",
                "--runs",
                "3",
                "--threshold",
                "1.0",
                "--json",
                "out.json",
            ]
        )

        self.assertEqual(
            commands[0][-8:],
            [
                "--case",
                "solo-commit",
                "--runs",
                "3",
                "--threshold",
                "1.0",
                "--json",
                "out.json",
            ],
        )

    def test_model_flag_replaces_the_default(self):
        _, commands = run_main([SKILL_DIR, "--model", "opus"])

        self.assertEqual(commands[0].count("--model"), 1)
        self.assertEqual(commands[0][-2:], ["--model", "opus"])

    def test_passes_unknown_flags_through_to_claude(self):
        _, commands = run_main([SKILL_DIR, "--max-cost-usd", "5"])

        self.assertEqual(commands[0][-2:], ["--max-cost-usd", "5"])

    def test_bare_json_forwards_the_flag_without_a_path(self):
        _, commands = run_main([SKILL_DIR, "--json"])

        self.assertEqual(commands[0][-1:], ["--json"])

    def test_bare_json_does_not_swallow_a_passthrough_flag(self):
        _, commands = run_main([SKILL_DIR, "--json", "--max-cost-usd", "5"])

        self.assertEqual(commands[0][-3:], ["--json", "--max-cost-usd", "5"])

    def test_flag_prefixes_pass_through_unchanged(self):
        _, commands = run_main([SKILL_DIR, "--mod", "x"])

        self.assertEqual(commands[0][-4:], ["--model", "sonnet", "--mod", "x"])

    def test_returns_the_eval_exit_code(self):
        status, _ = run_main([SKILL_DIR], exit_code=1)

        self.assertEqual(status, 1)

    def test_eval_child_runs_with_usage_logging_off(self):
        exits_zero_when_logging_is_off = [
            sys.executable,
            "-c",
            "import os, sys;"
            " sys.exit(os.environ.get('AGENTS_DOTFILES_USAGE_OFF') != '1')",
        ]

        status = runner.EvalCommand.create().run(exits_zero_when_logging_is_off)

        self.assertEqual(status, 0)


if __name__ == "__main__":
    unittest.main()
