import unittest
from pathlib import Path

from cli_test_support import (
    CliLaunchContract,
    CliWrapperTestCase,
    install_recording_cli,
)

SCRIPT = Path(__file__).resolve().parents[1] / "claude.py"


class ClaudeCliTests(CliLaunchContract, CliWrapperTestCase):
    CLI = "claude"
    SCRIPT = SCRIPT

    def test_pipes_prompt_to_claude_restricted_to_reads_and_git_history(self):
        install_recording_cli(self.bin_dir, "claude", exit_code=3)
        prompt = "Review $HOME and `backticks`.\nAlso keep 'quotes'.\n"

        result, recorded = self.run_recorded(self.TWO_DIRECTORIES, prompt)

        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(
            recorded["argv"],
            [
                "--restricted",
                "--strict-mcp-config",
                "--permission-mode",
                "dontAsk",
                "--tools",
                "Read,Grep,Glob,Bash",
                "--allowedTools",
                "Bash(git log:*)",
                "Bash(git show:*)",
                "Bash(git diff:*)",
                "Bash(git blame:*)",
                "Bash(git status:*)",
                "--disallowedTools",
                "Bash(git * --output*)",
                "--add-dir",
                "/repo/one",
                "--add-dir",
                "/repo/two",
                "--print",
            ],
        )
        self.assertEqual(recorded["stdin"], prompt)


if __name__ == "__main__":
    unittest.main()
