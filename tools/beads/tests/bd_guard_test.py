import json
import os
import pathlib
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[3]
BD_GUARD = REPO / "tools/beads/bin/bd-guard"
GUARD_COMMAND = "command -v bd-guard >/dev/null || exit 0; bd-guard"
FAKE_AWS_KEY = "AKIA" + "Q" * 16


def run_guard(stdin: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(BD_GUARD)],
        input=stdin,
        capture_output=True,
        text=True,
    )


def run_guard_on_command(command: str) -> subprocess.CompletedProcess:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    return run_guard(json.dumps(payload))


def committed_guard_commands() -> dict[str, list[str]]:
    claude = json.loads((REPO / "harnesses/claude/settings.json").read_text())
    codex = json.loads((REPO / "harnesses/codex/hooks.json").read_text())
    return {
        "claude": [h["command"] for h in claude["hooks"]["PreToolUse"][0]["hooks"]],
        "codex": [h["command"] for h in codex["hooks"]["PreToolUse"][0]["hooks"]],
    }


class BdGuardTests(unittest.TestCase):
    def test_blocks_home_path_in_remember(self):
        result = run_guard_on_command('bd remember "path /Users/me/x"')
        self.assertEqual(2, result.returncode)
        self.assertIn("bd-guard", result.stderr)
        self.assertIn("repo-relative", result.stderr)
        self.assertIn("by reference", result.stderr)

    def test_blocks_aws_key(self):
        result = run_guard_on_command('bd create "key ' + FAKE_AWS_KEY + '"')
        self.assertEqual(2, result.returncode)

    def test_allows_repo_relative_note(self):
        result = run_guard_on_command('bd remember "see tools/rtk/README.md"')
        self.assertEqual(0, result.returncode)
        self.assertEqual("", result.stdout)

    def test_checks_chained_and_prefixed_commands(self):
        chained = run_guard_on_command('cd x && bd remember "/home/bob/y"')
        prefixed = run_guard_on_command('FOO=1 bd update ad-1 --notes "/Users/a/b"')
        self.assertEqual(2, chained.returncode)
        self.assertEqual(2, prefixed.returncode)

    def test_blocks_bypass_shapes(self):
        commands = [
            '/opt/homebrew/bin/bd remember "/Users/me/x"',
            'sh -c "bd remember /Users/me/x"',
            'bd --json remember "/Users/me/x"',
            "echo `bd remember /Users/me/x`",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(2, run_guard_on_command(command).returncode)

    def test_allows_home_paths_outside_the_bd_write(self):
        commands = [
            "cd /Users/me/agents-dotfiles && bd close ad-1",
            'cd /Users/me/agents-dotfiles && bd create "plain title"',
            'grep -rn "bd remember" /Users/me/agents-dotfiles/tools',
            'sed -n 1,40p /Users/x/README.md | grep "bd close"',
            'bd create "title" --body-file /Users/me/notes.md',
            'bd create "title" --file /Users/me/notes.md',
            "bd close ad-1; ls /Users/me",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(0, run_guard_on_command(command).returncode)

    def test_allows_secret_shaped_text_inside_words(self):
        word = "task-" + "abcdefghijklmnopqrstuvwxyz"
        result = run_guard_on_command(f'bd create "{word}"')
        self.assertEqual(0, result.returncode)

    def test_blocks_standalone_sk_token(self):
        result = run_guard_on_command('bd create "key sk-' + "a" * 24 + '"')
        self.assertEqual(2, result.returncode)

    def test_ignores_non_write_bd_commands(self):
        self.assertEqual(0, run_guard_on_command("bd show /Users/me").returncode)

    def test_never_blocks_on_malformed_or_non_bash_payload(self):
        self.assertEqual(0, run_guard("not json").returncode)
        non_bash = json.dumps({"tool_name": "Read", "tool_input": {}})
        self.assertEqual(0, run_guard(non_bash).returncode)

    def test_guard_hook_exits_zero_without_bd_guard(self):
        for harness, commands in committed_guard_commands().items():
            with self.subTest(harness=harness):
                self.assertIn(GUARD_COMMAND, commands)
                result = subprocess.run(
                    ["/bin/bash", "-c", GUARD_COMMAND],
                    input="{}",
                    env={**os.environ, "PATH": "/usr/bin:/bin"},
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(0, result.returncode)


if __name__ == "__main__":
    unittest.main()
