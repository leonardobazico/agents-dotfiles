import unittest

from beads_test_support import REAL_BD
from session_hook_support import (
    CODEX_COMPACTION_EVENTS,
    SessionHookTestCase,
    codex_hook_command,
    run_hook,
    session_hook_commands,
)


class SessionHookContractTests(SessionHookTestCase):
    def test_every_harness_commits_a_session_start_hook(self):
        self.assertEqual(
            set(session_hook_commands()), {"claude", "codex", "antigravity"}
        )

    def test_hook_adds_no_context_without_bd(self):
        empty_path = self.make_dir("empty-path")
        for harness, command in session_hook_commands().items():
            with self.subTest(harness=harness):
                result = run_hook(command, self.root.as_posix(), self.home, empty_path)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_codex_compaction_hooks_add_no_context_without_bd(self):
        empty_path = self.make_dir("empty-path")
        for event in CODEX_COMPACTION_EVENTS:
            with self.subTest(event=event):
                result = run_hook(
                    codex_hook_command(event),
                    self.root.as_posix(),
                    self.home,
                    empty_path,
                )
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_codex_compaction_hooks_add_no_context_outside_a_beads_project(self):
        for kind, cwd in (
            ("git", self.make_dir("plain-git", git=True)),
            ("non-git", self.make_dir("plain-dir")),
        ):
            for event in CODEX_COMPACTION_EVENTS:
                with self.subTest(kind=kind, event=event):
                    result = run_hook(codex_hook_command(event), cwd, self.home)
                    self.assert_adds_no_context(result, "codex")

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_hook_adds_no_context_outside_a_beads_project(self):
        for kind, cwd in (
            ("git", self.make_dir("plain-git", git=True)),
            ("non-git", self.make_dir("plain-dir")),
        ):
            for harness, command in session_hook_commands().items():
                with self.subTest(harness=harness, kind=kind):
                    result = run_hook(command, cwd, self.home)
                    self.assert_adds_no_context(result, harness)


if __name__ == "__main__":
    unittest.main()
