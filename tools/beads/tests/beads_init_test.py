import itertools
import unittest

from beads_init_support import LOCAL_SETTINGS, MEMORY_OFF, BeadsInitTestCase
from beads_test_support import REAL_BD


@unittest.skipUnless(REAL_BD, "bd not installed")
class BeadsInitTests(BeadsInitTestCase):
    def test_stealth_leaves_git_status_clean_and_turns_native_memory_off(self):
        self.assert_succeeds(self.run_init("--stealth"))

        self.assertTrue((self.repo / ".beads").is_dir())
        self.assertEqual(self.git_status(), "")
        self.assertEqual(self.local_settings(), MEMORY_OFF)

    def test_shared_tracks_beads_without_agent_files(self):
        self.assert_succeeds(self.run_init("--shared"))

        tracked = self.git("ls-files").splitlines()
        self.assertIn(".beads/config.yaml", tracked)
        for agent_file in ("AGENTS.md", "CLAUDE.md", ".claude/settings.json"):
            self.assertNotIn(agent_file, tracked)
        self.assertEqual(self.git_status(), "")
        self.assertEqual(self.local_settings(), MEMORY_OFF)

    def test_acts_on_the_repo_root_from_a_subdirectory(self):
        package = self.repo / "pkg"
        package.mkdir()

        self.assert_succeeds(self.run_init("--stealth", cwd=package))

        self.assertTrue((self.repo / ".beads").is_dir())
        self.assertEqual(self.local_settings(), MEMORY_OFF)
        self.assertEqual(list(package.iterdir()), [])

    def test_works_in_a_submodule(self):
        library = self.sandbox.make_repo("library")
        self.git("submodule", "add", "-q", str(library), "library")
        submodule = self.repo / "library"

        self.assert_succeeds(self.run_init("--stealth", cwd=submodule))
        self.assert_succeeds(self.run_init("--adopt", cwd=submodule))

        self.assertTrue((submodule / ".beads").is_dir())
        self.assertEqual(self.git_status(submodule), "")

    def test_failed_init_can_be_retried_with_either_tier(self):
        tiers = ("--stealth", "--shared")
        for failed, retried in itertools.product(tiers, tiers):
            with self.subTest(failed=failed, retried=retried):
                repo = self.sandbox.make_repo(f"Foo Bar {failed} {retried}")
                exclude = repo / ".git/info/exclude"
                original_exclude = exclude.read_text()

                self.assertNotEqual(self.run_init(failed, cwd=repo).returncode, 0)
                self.assertFalse((repo / ".beads").exists())
                self.assertFalse((repo / LOCAL_SETTINGS).exists())
                self.assertEqual(self.git_status(repo), "")
                self.assertEqual(exclude.read_text(), original_exclude)

                result = self.run_init(retried, "--prefix", "foo", cwd=repo)
                self.assert_succeeds(result)
                tracked = ".beads/config.yaml" in self.git("ls-files", cwd=repo)
                self.assertEqual(tracked, retried == "--shared")

    def test_keeps_other_local_settings(self):
        self.write_local_settings('{"model": "x"}')

        self.assert_succeeds(self.run_init("--stealth"))

        self.assertEqual(self.local_settings(), {"model": "x", **MEMORY_OFF})


if __name__ == "__main__":
    unittest.main()
