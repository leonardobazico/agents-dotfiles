import subprocess
import tempfile
import unittest
from pathlib import Path

from codex_evals_support import workspaces

SKILL_DIR = Path("shared/skills/demo")
HIDDEN = [SKILL_DIR / "SKILL.md", SKILL_DIR / "evals"]


def git(repo, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(repo), *arguments], text=True
    ).strip()


class EvalWorkspaceTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.source = Path(temporary_directory.name) / "source"
        for relative in ("SKILL.md", "evals/case/prompt.md", "scripts/helper.py"):
            path = self.source / SKILL_DIR / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("content\n", encoding="utf-8")
        git(self.source.parent, "init", "--quiet", str(self.source))
        git(self.source, "add", ".")
        self.commit("initial")
        self.pinned = git(self.source, "rev-parse", "HEAD")
        (self.source / SKILL_DIR / "scripts/helper.py").write_text("changed\n")
        self.commit("update helper")

    def commit(self, subject):
        git(
            self.source,
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "--no-verify",
            "-qam",
            subject,
        )

    def test_prepare_clones_without_hidden_paths_and_cleans_up(self):
        workspace = workspaces.EvalWorkspace.create()

        with workspace.prepare(
            self.source, HIDDEN, git(self.source, "rev-parse", "HEAD")
        ) as clone:
            self.assertNotEqual(clone, self.source)
            self.assertTrue((clone / SKILL_DIR / "scripts/helper.py").is_file())
            self.assertFalse((clone / SKILL_DIR / "SKILL.md").exists())
            self.assertFalse((clone / SKILL_DIR / "evals").exists())
            remotes = subprocess.run(
                ["git", "-C", str(clone), "remote"], capture_output=True, text=True
            )
            self.assertEqual(remotes.stdout, "")
            for hidden in HIDDEN:
                lookup = subprocess.run(
                    ["git", "-C", str(clone), "cat-file", "-e", f"HEAD:{hidden}"],
                    capture_output=True,
                )
                self.assertNotEqual(lookup.returncode, 0, hidden)
            status = subprocess.run(
                ["git", "-C", str(clone), "status", "--porcelain"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(status.stdout, "")

        self.assertFalse(clone.exists())
        self.assertTrue((self.source / SKILL_DIR / "SKILL.md").is_file())
        self.assertTrue((self.source / SKILL_DIR / "evals").is_dir())

    def test_prepare_resets_the_clone_to_the_revision(self):
        workspace = workspaces.EvalWorkspace.create()

        git(self.source, "tag", "after-pin")
        later = git(self.source, "rev-parse", "HEAD")

        with workspace.prepare(self.source, HIDDEN, self.pinned) as clone:
            self.assertEqual(git(clone, "rev-parse", "HEAD^"), self.pinned)
            self.assertNotIn(later, git(clone, "rev-list", "--all").splitlines())
            self.assertTrue(git(clone, "branch", "--show-current"))
            self.assertEqual(
                (clone / SKILL_DIR / "scripts/helper.py").read_text(), "content\n"
            )

    def test_prepare_succeeds_when_hidden_paths_are_uncommitted(self):
        git(self.source, "rm", "-qr", "--cached", *(str(path) for path in HIDDEN))
        self.commit("untrack skill")
        revision = git(self.source, "rev-parse", "HEAD")
        workspace = workspaces.EvalWorkspace.create()

        with workspace.prepare(self.source, HIDDEN, revision) as clone:
            self.assertEqual(git(clone, "rev-parse", "HEAD^"), revision)
            self.assertEqual(git(clone, "status", "--porcelain"), "")

    def test_null_workspace_does_not_touch_the_filesystem(self):
        workspace = workspaces.EvalWorkspace.create_null()

        with workspace.prepare(
            self.source, HIDDEN, git(self.source, "rev-parse", "HEAD")
        ) as clone:
            self.assertFalse(clone.exists())

        self.assertTrue((self.source / SKILL_DIR / "SKILL.md").is_file())
        self.assertEqual(workspace.track_preparations()[0]["workspace"], clone)


if __name__ == "__main__":
    unittest.main()
