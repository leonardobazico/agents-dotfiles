import subprocess
import sys
import unittest
from pathlib import Path

from adapted_plugin_fixture import (
    SCRIPT,
    AssembleTestCase,
    make_claude_code_tree,
    write,
)


class InstallOpenCodeTest(AssembleTestCase):
    def install(self, config: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "install-opencode",
                str(self.out),
                str(config),
            ],
            capture_output=True,
            text=True,
        )

    def test_copies_skills_and_the_pstack_folder_into_the_config(self):
        self.assemble("opencode", make_claude_code_tree(self.work))
        config = self.work / "config"

        result = self.install(config)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((config / "skills" / "swarm" / "SKILL.md").exists())
        self.assertTrue(
            (config / "pstack" / "docs" / "harness" / "opencode.md").exists()
        )

    def test_a_rerun_removes_skills_the_new_version_dropped(self):
        tree = make_claude_code_tree(self.work)
        self.assemble("opencode", tree)
        config = self.work / "config"
        self.install(config)
        (tree / "skills" / "correct" / "SKILL.md").unlink()
        (tree / "skills" / "correct").rmdir()
        self.assemble("opencode", tree)

        result = self.install(config)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((config / "skills" / "correct").exists())
        self.assertTrue((config / "skills" / "swarm").exists())

    def test_refuses_to_overwrite_a_skill_it_did_not_install(self):
        self.assemble("opencode", make_claude_code_tree(self.work))
        config = self.work / "config"
        write(config / "skills" / "swarm" / "SKILL.md", "someone else's skill\n")

        result = self.install(config)

        self.assertEqual(result.returncode, 1)
        self.assertIn("swarm", result.stderr)
        self.assertEqual(
            (config / "skills" / "swarm" / "SKILL.md").read_text(),
            "someone else's skill\n",
        )


if __name__ == "__main__":
    unittest.main()
