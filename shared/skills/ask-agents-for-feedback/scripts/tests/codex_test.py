import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cli_test_support import CliLaunchContract

SCRIPT = Path(__file__).resolve().parents[1] / "codex.py"
ISOLATED_READONLY_EXEC = [
    "exec",
    "--sandbox",
    "read-only",
    "--strict-config",
    "--ignore-user-config",
    "--ignore-rules",
    "--disable",
    "apps",
    "--disable",
    "plugins",
    "-c",
    'approval_policy="never"',
]


class CodexCliTests(CliLaunchContract, unittest.TestCase):
    CLI = "codex"
    SCRIPT = SCRIPT

    def test_runs_readonly_and_preserves_prompt_output_and_exit_status(self):
        prompt = "Line 1 with $HOME and `backticks`\nLine 2 with 'quotes'\n\n"
        with tempfile.TemporaryDirectory() as bin_dir:
            codex = Path(bin_dir) / "codex"
            codex.write_text(
                '#!/bin/sh\nprintf "%s\\n" "$@" >&2\n/bin/cat\nexit 23\n',
                encoding="utf-8",
            )
            codex.chmod(0o700)
            for arguments in (
                [],
                ["--add-dir", "/review files", "--add-dir", "/other"],
            ):
                with self.subTest(arguments=arguments):
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), *arguments],
                        input=prompt,
                        capture_output=True,
                        text=True,
                        env={**os.environ, "PATH": bin_dir},
                        timeout=5,
                    )
                    self.assertEqual(result.returncode, 23, result.stderr)
                    self.assertEqual(result.stdout, prompt)
                    self.assertEqual(
                        result.stderr.splitlines(),
                        [*ISOLATED_READONLY_EXEC, *arguments],
                    )
