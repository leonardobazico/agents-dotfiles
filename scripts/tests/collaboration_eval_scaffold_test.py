import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from collaboration_eval_history_test import EVALS_DIR, REPO_ROOT

SKILL_DIR = EVALS_DIR.parent.relative_to(REPO_ROOT)
CONTROL_SCAFFOLD = EVALS_DIR / "control" / "scaffold.sh"


def git_output(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


class CollaborationEvalScaffoldTests(unittest.TestCase):
    def test_every_case_scaffold_links_to_the_shared_workspace_script(self):
        scaffolds = sorted(
            prompt.with_name("scaffold.sh") for prompt in EVALS_DIR.glob("*/prompt.md")
        )
        self.assertEqual(len(scaffolds), 12)

        for scaffold in scaffolds:
            self.assertTrue(scaffold.is_symlink(), str(scaffold))
            self.assertEqual(
                os.readlink(scaffold), "../prepare-workspace.sh", str(scaffold)
            )

    def test_scaffold_prepares_a_pinned_clone_without_the_skill(self):
        revision_file = EVALS_DIR / "history-revision"
        pinned = git_output(REPO_ROOT, "rev-parse", revision_file.read_text().strip())
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            git_output(REPO_ROOT, "clone", "--quiet", str(REPO_ROOT), str(source))
            git_output(source, "tag", "after-pin")
            later = git_output(source, "rev-parse", "HEAD")
            for path in (
                CONTROL_SCAFFOLD,
                EVALS_DIR / "prepare-workspace.sh",
                revision_file,
            ):
                destination = source / path.relative_to(REPO_ROOT)
                destination.unlink(missing_ok=True)
                shutil.copyfile(path, destination, follow_symlinks=False)
            # claude plugin eval runs scaffold_script by its resolved real path
            scaffold = (source / CONTROL_SCAFFOLD.relative_to(REPO_ROOT)).resolve()
            workspace = Path(directory) / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                ["bash", str(scaffold)],
                cwd=workspace,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(git_output(workspace, "rev-parse", "HEAD^"), pinned)
            self.assertNotIn(
                later, git_output(workspace, "rev-list", "--all").splitlines()
            )
            self.assertEqual(git_output(workspace, "remote"), "")
            self.assertFalse((workspace / SKILL_DIR / "SKILL.md").exists())
            self.assertFalse((workspace / SKILL_DIR / "evals").exists())
            self.assertEqual(git_output(workspace, "status", "--porcelain"), "")

    def test_scaffold_stops_on_the_first_failure(self):
        self.assertEqual(
            CONTROL_SCAFFOLD.read_text().splitlines()[1], "set -euo pipefail"
        )
