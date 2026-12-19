import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from adapted_plugin_fixture import write

SCRIPT = Path(__file__).resolve().parents[1] / "install_skill_subset.py"
LEDGER = ".cursor-team-kit-installed-skills.txt"


class SkillSubsetTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work)
        self.plugin = self.work / "cursor-team-kit"
        for name in ("deslop", "control-ui", "control-cli", "fix-ci"):
            write(self.plugin / "skills" / name / "SKILL.md", f"name: {name}\n")
        self.subset = self.work / "skills.txt"
        self.skills = self.work / "skills"

    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], capture_output=True, text=True
        )

    def install(self, subset_text: str) -> subprocess.CompletedProcess:
        self.subset.write_text(subset_text)
        return self.run_script(
            "install", str(self.plugin), str(self.subset), str(self.skills)
        )


class InstallSkillSubsetTest(SkillSubsetTestCase):
    def test_copies_only_the_listed_skills_and_writes_the_ledger(self):
        result = self.install("# subset\ndeslop  \n\ncontrol-ui\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.skills / "deslop" / "SKILL.md").exists())
        self.assertTrue((self.skills / "control-ui" / "SKILL.md").exists())
        self.assertFalse((self.skills / "fix-ci").exists())
        self.assertEqual((self.skills / LEDGER).read_text(), "control-ui\ndeslop\n")

    def test_creates_a_missing_skills_directory(self):
        self.skills = self.work / "fresh" / "skills"

        result = self.install("deslop\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.skills / "deslop" / "SKILL.md").exists())

    def test_a_rerun_removes_a_skill_dropped_from_the_subset(self):
        self.install("deslop\ncontrol-ui\n")

        result = self.install("deslop\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.skills / "control-ui").exists())
        self.assertTrue((self.skills / "deslop" / "SKILL.md").exists())

    def test_a_rerun_reinstalls_a_ledgered_skill_deleted_by_hand(self):
        self.install("deslop\n")
        shutil.rmtree(self.skills / "deslop")

        result = self.install("deslop\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.skills / "deslop" / "SKILL.md").exists())

    def test_refuses_a_folder_it_did_not_install(self):
        write(self.skills / "deslop" / "SKILL.md", "mine\n")

        result = self.install("deslop\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("deslop", result.stderr)
        self.assertEqual((self.skills / "deslop" / "SKILL.md").read_text(), "mine\n")

    def test_refuses_a_symlink_including_a_dangling_one(self):
        stowed = self.work / "stowed" / "control-ui"
        write(stowed / "SKILL.md", "stowed\n")
        self.skills.mkdir()
        (self.skills / "control-ui").symlink_to(stowed)
        (self.skills / "deslop").symlink_to(self.work / "nowhere")

        result = self.install("deslop\ncontrol-ui\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("deslop", result.stderr)
        self.assertIn("control-ui", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertTrue((self.skills / "deslop").is_symlink())
        self.assertEqual((stowed / "SKILL.md").read_text(), "stowed\n")

    def test_a_listed_name_missing_from_the_checkout_fails(self):
        result = self.install("deslop\nverify-this\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("verify-this", result.stderr)
        self.assertFalse((self.skills / "deslop").exists())

    def test_unknown_arguments_print_usage(self):
        result = self.run_script("deploy")

        self.assertEqual(result.returncode, 2)
        self.assertIn("Usage", result.stderr)


class CheckSkillSubsetTest(SkillSubsetTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tree = self.work / "claude-code"

    def check(self, subset_text: str) -> subprocess.CompletedProcess:
        self.subset.write_text(subset_text)
        return self.run_script(
            "check", str(self.tree), str(self.plugin), str(self.subset)
        )

    def test_check_passes_when_every_referenced_skill_is_listed(self):
        write(
            self.tree / "skills" / "poteto-mode" / "SKILL.md",
            "Run `/deslop` from `cursor-team-kit`.\n",
        )

        result = self.check("deslop\n")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_check_names_an_unlisted_skill_referenced_from_a_skill(self):
        write(
            self.tree / "skills" / "poteto-mode" / "SKILL.md",
            "Run `/deslop`, then `fix-ci`.\n",
        )

        result = self.check("deslop\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("fix-ci", result.stderr)
        self.assertIn("skills/poteto-mode/SKILL.md", result.stderr)

    def test_check_names_an_unlisted_skill_referenced_from_an_agent_file(self):
        write(self.tree / "agents" / "poteto-agent.md", "Ship with `/control-ui`.\n")

        result = self.check("deslop\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("control-ui", result.stderr)
        self.assertIn("agents/poteto-agent.md", result.stderr)

    def test_check_ignores_bare_words_and_longer_names(self):
        write(
            self.tree / "skills" / "poteto-mode" / "SKILL.md",
            "fix-ci is a word and `fix-ci-extra` is not ours.\n",
        )

        result = self.check("deslop\n")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_check_fails_when_the_referencing_tree_is_absent(self):
        result = self.check("deslop\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn(str(self.tree), result.stderr)


if __name__ == "__main__":
    unittest.main()
