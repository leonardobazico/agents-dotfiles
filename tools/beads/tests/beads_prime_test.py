import os
import pathlib
import sys
import unittest

from beads_test_support import BEADS_BIN, REAL_BD, REPO
from session_hook_support import (
    SessionHookTestCase,
    added_context,
    codex_hook_command,
    run_hook,
    session_hook_commands,
)

RULES = (REPO / "tools/beads/beads-rules.md").read_text().strip()
CLAUDE_CONTEXT_CAP = 10_000
CLAUDE_PREVIEW_LENGTH = 2_000


class BeadsPrimeTests(SessionHookTestCase):
    def test_beads_prime_adds_no_context_when_bd_is_missing(self):
        python_only = self.make_dir("python-only")
        os.symlink(sys.executable, os.path.join(python_only, "python3"))
        path = f"{BEADS_BIN}{os.pathsep}{python_only}"
        for harness, command in session_hook_commands().items():
            with self.subTest(harness=harness):
                result = run_hook(command, str(self.root), self.home, path)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_hooks_run_this_repos_beads_prime(self):
        commands = {
            **session_hook_commands(),
            "codex prompt": codex_hook_command("UserPromptSubmit"),
        }
        del commands["antigravity"]
        for harness, command in commands.items():
            with self.subTest(harness=harness):
                self.assertIn("; beads-prime ", command)
                found = run_hook("command -v beads-prime", str(self.root), self.home)
                self.assertEqual(found.stdout.strip(), str(BEADS_BIN / "beads-prime"))

    def test_global_agents_file_does_not_mention_beads(self):
        global_agents = (REPO / "shared/agents-md/AGENTS.md").read_text()
        self.assertFalse("beads" in global_agents.lower())

    def test_nothing_a_repo_sees_names_the_dotfiles(self):
        scripts = [path for path in BEADS_BIN.iterdir() if path.is_file()]
        for path in [REPO / "tools/beads/beads-rules.md", *scripts]:
            for dotfiles_name in ("agents-dotfiles", "make "):
                with self.subTest(file=path.name, name=dotfiles_name):
                    self.assertNotIn(dotfiles_name, path.read_text())

    def assert_starts_with_rules(self, context: str):
        self.assertEqual(context[: len(RULES)], RULES)

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_codex_restores_context_on_the_first_prompt_after_compaction(self):
        repo = self.init_stealth_beads_project()
        run_hook(codex_hook_command("PostCompact"), repo, self.home)
        result = run_hook(codex_hook_command("UserPromptSubmit"), repo, self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_starts_with_rules(added_context(result.stdout, "codex"))

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_hook_emits_context_in_a_beads_subdirectory(self):
        repo = self.init_stealth_beads_project()
        nested = pathlib.Path(repo, "sub", "dir")
        nested.mkdir(parents=True)
        for harness, command in session_hook_commands().items():
            with self.subTest(harness=harness):
                result = run_hook(command, str(nested), self.home)
                self.assertEqual(result.returncode, 0, result.stderr)
                context = added_context(result.stdout, harness)
                self.assert_starts_with_rules(context)
                self.assertIn("bd ready", context)

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_rules_survive_the_context_cap(self):
        self.assertLess(len(RULES), CLAUDE_PREVIEW_LENGTH)
        repo = self.init_stealth_beads_project()
        for number in range(30):
            memory = f"memory {number} " + "durable project fact " * 6
            self.run_bd(repo, "remember", memory, "--key", f"fact-{number}")

        result = run_hook(session_hook_commands()["claude"], repo, self.home)

        context = added_context(result.stdout)
        self.assertGreater(len(context), CLAUDE_CONTEXT_CAP)
        self.assert_starts_with_rules(context)

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_beads_prime_finds_its_rules_through_a_symlink(self):
        repo = self.init_stealth_beads_project()
        linked = self.root / "linked-beads-prime"
        linked.symlink_to(BEADS_BIN / "beads-prime")

        result = run_hook(f"{linked} prime --hook-json", repo, self.home)

        self.assert_starts_with_rules(added_context(result.stdout))


if __name__ == "__main__":
    unittest.main()
