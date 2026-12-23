import pathlib
import unittest

from beads_init_support import LOCAL_SETTINGS, MEMORY_OFF, BeadsInitTestCase
from beads_test_support import REAL_BD, SHARED_INIT, STEALTH_INIT

BD_WITHOUT_A_PLAN = """\
#!/bin/sh
if [ "$1" = bootstrap ]; then echo 'not json'; exit 0; fi
exec "{real_bd}" "$@"
"""


@unittest.skipUnless(REAL_BD, "bd not installed")
class BeadsInitAdoptTests(BeadsInitTestCase):
    def clone_shared_repo(self, push_issues: bool) -> tuple[pathlib.Path, str]:
        origin = self.sandbox.root / "origin.git"
        self.git("init", "-q", "--bare", str(origin))
        self.git("remote", "add", "origin", str(origin))
        self.git("push", "-qu", "origin", "main")
        self.sandbox.output(SHARED_INIT, self.repo)
        issue = self.sandbox.create_issue(self.repo)
        self.git("push", "-q", "origin", "main")
        if push_issues:
            self.sandbox.output(["bd", "dolt", "push", "--yes"], self.repo)
        clone = self.sandbox.root / "clone"
        self.git("clone", "-q", str(origin), str(clone))
        return clone, issue

    def start_agent_session(self, repo: pathlib.Path):
        self.sandbox.output(["bd", "prime", "--hook-json"], repo)

    def path_with_bd_that_has_no_plan(self) -> str:
        tools = self.sandbox.root / "stub"
        tools.mkdir()
        stub = tools / "bd"
        stub.write_text(BD_WITHOUT_A_PLAN.format(real_bd=REAL_BD))
        stub.chmod(0o755)
        return f"{tools}:{self.sandbox.env['PATH']}"

    def assert_adopts(self, clone: pathlib.Path, issue: str):
        self.assert_succeeds(self.run_init("--adopt", cwd=clone))
        self.assertIn(issue, self.sandbox.output(["bd", "ready"], clone))
        self.assertEqual(self.git_status(clone), "")
        self.assertEqual(self.local_settings(clone), MEMORY_OFF)

    def assert_refuses_to_adopt(self, clone: pathlib.Path, reason: str, path=None):
        result = self.run_init("--adopt", cwd=clone, path=path)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertFalse((clone / LOCAL_SETTINGS).exists())
        self.assertEqual(self.git_status(clone), "")

    def test_adopt_makes_a_shared_clone_usable(self):
        clone, issue = self.clone_shared_repo(push_issues=True)
        self.assert_adopts(clone, issue)

    def test_adopt_replaces_the_empty_database_a_session_created(self):
        clone, issue = self.clone_shared_repo(push_issues=True)
        self.start_agent_session(clone)
        self.assert_adopts(clone, issue)

    def test_adopt_refuses_a_clone_whose_issues_were_never_pushed(self):
        clone, _ = self.clone_shared_repo(push_issues=False)
        self.assert_refuses_to_adopt(clone, "bd dolt push")

        self.start_agent_session(clone)
        self.assert_refuses_to_adopt(clone, "bd dolt push")
        self.assertTrue((clone / ".beads/embeddeddolt").is_dir())

    def test_adopt_refuses_when_bd_gives_no_plan(self):
        clone, _ = self.clone_shared_repo(push_issues=True)
        path = self.path_with_bd_that_has_no_plan()
        self.assert_refuses_to_adopt(clone, "bd bootstrap --dry-run", path)

    def test_adopt_only_changes_local_settings(self):
        self.sandbox.output(STEALTH_INIT, self.repo)
        head = self.git("rev-parse", "HEAD")

        self.assert_succeeds(self.run_init("--adopt"))

        self.assertEqual(self.local_settings(), MEMORY_OFF)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_adopt_adds_one_exclude_line_and_keeps_existing_ones(self):
        self.sandbox.output(SHARED_INIT, self.repo)
        exclude = self.repo / ".git/info/exclude"
        exclude.write_text("mine.txt")

        self.assert_succeeds(self.run_init("--adopt"))
        self.assert_succeeds(self.run_init("--adopt"))

        lines = exclude.read_text().splitlines()
        self.assertEqual(lines, ["mine.txt", str(LOCAL_SETTINGS)])

    def test_creates_a_missing_exclude_file(self):
        self.sandbox.output(SHARED_INIT, self.repo)
        for leftover in (self.repo / ".git/info").iterdir():
            leftover.unlink()
        (self.repo / ".git/info").rmdir()

        self.assert_succeeds(self.run_init("--adopt"))

        self.assertEqual(self.git_status(), "")


if __name__ == "__main__":
    unittest.main()
