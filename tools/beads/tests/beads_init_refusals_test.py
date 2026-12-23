import os
import pathlib
import sys
import unittest

from beads_init_support import LOCAL_SETTINGS, BeadsInitTestCase
from beads_test_support import REAL_BD


@unittest.skipUnless(REAL_BD, "bd not installed")
class BeadsInitRefusalTests(BeadsInitTestCase):
    def assert_refuses(self, reason: str, *args: str, cwd=None, path=None):
        directory = cwd or self.repo
        before = self.written_state(directory)

        result = self.run_init(*args, cwd=directory, path=path)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("beads-init: refused: ", result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertEqual(self.written_state(directory), before)

    def written_state(self, directory: pathlib.Path) -> tuple[bool, bytes | None]:
        settings = directory / LOCAL_SETTINGS
        content = settings.read_bytes() if settings.exists() else None
        return (directory / ".beads").exists(), content

    def path_without_bd(self) -> str:
        tools = self.sandbox.root / "no-bd"
        tools.mkdir()
        (tools / "python3").symlink_to(sys.executable)
        return os.pathsep.join([str(tools), "/usr/bin", "/bin"])

    def test_refuses_where_beads_cannot_work(self):
        plain_directory = self.sandbox.root / "plain"
        plain_directory.mkdir()
        worktree = self.sandbox.root / "worktree"
        self.git("worktree", "add", "-q", str(worktree))
        path = self.path_without_bd()

        for tier in ("--stealth", "--shared", "--adopt"):
            with self.subTest(tier=tier, case="no bd"):
                self.assert_refuses("bd is not installed", tier, path=path)
            with self.subTest(tier=tier, case="no git repo"):
                self.assert_refuses("git repository", tier, cwd=plain_directory)
            with self.subTest(tier=tier, case="linked worktree"):
                self.assert_refuses("main checkout", tier, cwd=worktree)

    def test_refuses_a_tier_that_does_not_match_the_store(self):
        self.assert_refuses("--stealth or --shared", "--adopt")
        (self.repo / ".beads").mkdir()
        self.assert_refuses("--adopt", "--stealth")
        self.assert_refuses("--adopt", "--shared")

    def test_shared_refuses_a_dirty_working_tree(self):
        (self.repo / "draft.txt").write_text("draft\n")

        self.assert_refuses("clean working tree", "--shared")

    def test_refuses_local_settings_that_are_not_a_json_object(self):
        self.write_local_settings("[1")
        self.assert_refuses("not a JSON object", "--stealth")
        self.assert_refuses("not a JSON object", "--shared")

        (self.repo / LOCAL_SETTINGS).write_text("[1]")
        self.assert_refuses("not a JSON object", "--stealth")
        (self.repo / ".beads").mkdir()
        self.assert_refuses("not a JSON object", "--adopt")

    def test_refuses_tracked_local_settings(self):
        self.write_local_settings("{}")
        self.git("add", "-A")
        self.git("commit", "-qm", "chore: track settings")

        self.assert_refuses("git rm --cached", "--stealth")
        self.assert_refuses("git rm --cached", "--shared")
        (self.repo / ".beads").mkdir()
        self.assert_refuses("git rm --cached", "--adopt")

    def test_rejects_bad_usage(self):
        for arguments in (
            [],
            ["--stealth", "--shared"],
            ["--adopt", "--prefix", "x"],
        ):
            with self.subTest(arguments=arguments):
                result = self.run_init(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage: beads-init", result.stderr)


if __name__ == "__main__":
    unittest.main()
