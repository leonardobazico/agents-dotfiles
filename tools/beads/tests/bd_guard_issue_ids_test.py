import json
import pathlib
import subprocess
import sys
import unittest

from beads_test_support import (
    BEADS_BIN,
    REAL_BD,
    SHARED_INIT,
    STEALTH_INIT,
    Sandbox,
)

BD_GUARD = BEADS_BIN / "bd-guard"


@unittest.skipUnless(REAL_BD, "bd not installed")
class IssueIdGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sandbox = Sandbox(cls)
        cls.plain = cls.sandbox.make_repo("plain")
        cls.stealth = cls.sandbox.make_repo("home/work/client api")
        cls.sandbox.output([*STEALTH_INIT, "--prefix", "api"], cls.stealth)
        cls.issue = cls.sandbox.create_issue(cls.stealth)
        cls.ephemeral_issue = cls.sandbox.create_issue(cls.stealth, "--ephemeral")
        cls.stealth_worktree = cls.add_worktree(cls.stealth, "stealth-worktree")
        cls.shared = cls.sandbox.make_repo("shared")
        cls.shared_worktree = cls.add_worktree(cls.shared, "old-branch")
        cls.sandbox.output(SHARED_INIT, cls.shared)
        cls.shared_issue = cls.sandbox.create_issue(cls.shared)

    @classmethod
    def add_worktree(cls, repo: pathlib.Path, name: str) -> pathlib.Path:
        worktree = cls.sandbox.root / name
        cls.sandbox.output(["git", "worktree", "add", "-q", str(worktree)], repo)
        return worktree

    def run_guard_in(
        self, cwd: pathlib.Path, command: str
    ) -> subprocess.CompletedProcess:
        payload = {"cwd": str(cwd), "tool_input": {"command": command}}
        return subprocess.run(
            [sys.executable, str(BD_GUARD)],
            input=json.dumps(payload),
            cwd=self.sandbox.root,
            env=self.sandbox.env,
            capture_output=True,
            text=True,
        )

    def assert_blocks(self, cwd: pathlib.Path, commands: list[str], issue=None):
        for command in commands:
            with self.subTest(command=command):
                result = self.run_guard_in(cwd, command)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(
                    f"blocked beads issue id {issue or self.issue} in", (result.stderr)
                )

    def assert_allows(self, cwd: pathlib.Path, commands: list[str]):
        for command in commands:
            with self.subTest(command=command):
                result = self.run_guard_in(cwd, command)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")

    def test_blocks_a_real_issue_id_in_a_stealth_repo(self):
        self.assert_blocks(
            self.stealth,
            [
                f'git commit -m "fix ({self.issue})"',
                f'git commit -am "{self.issue}"',
                f'git -c core.editor=true commit -m "{self.issue}"',
                f'git tag -a v1 -m "{self.issue}"',
                f'git merge x -m "{self.issue}"',
                f'gh pr create --title "x" --body "Closes {self.issue}"',
                f'gh pr merge 1 --body "{self.issue}"',
                f'gh issue comment 1 -b "{self.issue}"',
                f'gh release create v1 --notes "{self.issue}"',
            ],
        )

    def test_blocks_an_ephemeral_issue_id(self):
        command = f'git commit -m "{self.ephemeral_issue}"'
        self.assert_blocks(self.stealth, [command], self.ephemeral_issue)

    def test_blocks_an_id_after_bd_is_named_in_the_message(self):
        command = f'git commit -m "docs: explain bd prime ({self.issue})"'
        self.assert_blocks(self.stealth, [command])

    def test_blocks_an_id_in_a_multi_line_command(self):
        heredocs = [
            "git commit -m \"$(cat <<'EOF'\n"
            f'{first_line}\n\nRefs {self.issue}\nEOF\n)"'
            for first_line in ("fix: x", '27" x', '"a; b"')
        ]
        continued = f'gh pr create -t x \\\n  --body "Closes {self.issue}"'
        self.assert_blocks(self.stealth, [continued, *heredocs])

    def test_blocks_an_id_on_a_message_line_that_starts_with_bd(self):
        self.assert_blocks(
            self.stealth,
            [
                "git commit -m \"$(cat <<'EOF'\n"
                f'fix: say "hi"\n\nbd now tracks {self.issue}\nEOF\n)"',
                f"git commit -F - <<'EOF'\nbd now tracks {self.issue}\nEOF",
                f'git commit -m "fix: x\n\nbd tracks {self.issue}"',
                f'git commit -m "fix (bd issue {self.issue})"',
            ],
        )

    def test_blocks_an_id_beside_an_unusable_directory(self):
        command = f'git commit -m "{self.issue}: cd {"x" * 2000}"'
        self.assert_blocks(self.stealth, [command])

    def test_a_missing_working_directory_never_fails_the_session(self):
        for directory in ("/nowhere", "bad\0name"):
            with self.subTest(directory=directory):
                self.assert_allows(pathlib.Path(directory), ['git commit -m "x"'])

    def test_checks_every_repo_the_command_targets(self):
        commit = f'git commit -m "{self.issue}"'
        parent, name = self.stealth.parent, self.stealth.name
        self.assert_blocks(
            self.plain,
            [
                f'cd "{self.stealth}" && {commit}',
                f'cd "{self.stealth}"; {commit}',
                f'cd "{self.stealth}"\n{commit}',
                f"cd {parent} && cd '{name}' && {commit}",
                f"cd {parent} && cd client\\ api && {commit}",
                f"cd ~/work && cd '{name}' && {commit}",
                f'pushd "{self.stealth}" && {commit}',
                f'git -C "{self.stealth}" commit -m "{self.issue}"',
            ],
        )

    def test_blocks_in_a_linked_worktree(self):
        self.assert_blocks(self.stealth_worktree, [f'git commit -m "{self.issue}"'])

    def test_allows_words_that_only_look_like_ids(self):
        self.assert_allows(
            self.stealth,
            [
                'git commit -m "add api-client"',
                f'git commit -m "{self.issue[:-1]}"',
                f'git commit -m "my-{self.issue}"',
            ],
        )

    def test_allows_the_word_beads(self):
        command = 'git commit -m "docs(beads): explain bd prime"'
        self.assert_allows(self.stealth, [command])

    def test_allows_ids_in_bd_commands(self):
        self.assert_allows(
            self.stealth,
            [
                f'git commit -m "x" && bd close {self.issue}',
                f'bd close {self.issue} --reason "done" && git commit -m "x"',
                f'bd close {self.issue} --reason "a; b" && git commit -m "x"',
                f'git commit -m "don\'t" && bd close {self.issue}',
                f"git log --grep {self.issue}",
            ],
        )

    def test_allows_ids_in_shared_and_plain_repos(self):
        shared_commit = f'git commit -m "{self.shared_issue}"'
        self.assert_allows(self.shared, [shared_commit])
        self.assert_allows(self.shared_worktree, [shared_commit])
        self.assert_allows(self.plain, [f'git commit -m "{self.issue}"'])


if __name__ == "__main__":
    unittest.main()
