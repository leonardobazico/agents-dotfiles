import importlib
import sys
import unittest
from pathlib import Path

from usage_test_support import UsageHomeTestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
agents = importlib.import_module("usage_log.agents")

IMPORT_ERROR = "usage_log is broken"


class BrokenInstallTests(UsageHomeTestCase):
    def setUp(self):
        super().setUp()
        cli = self.repo / "tools/usage/usage_log/cli.py"
        cli.write_text(f"raise ImportError({IMPORT_ERROR!r})\n")

    def test_hook_modes_fail_open_with_the_agent_reply(self):
        for agent, hooks in agents.AGENT_HOOKS.items():
            with self.subTest(agent=agent):
                result = self.run_agent(agent, "{}")

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, hooks.reply)
                self.assertEqual(result.stderr, "")

    def test_human_modes_surface_the_import_error(self):
        for mode in (["summary"], ["rule-check", "tone-1"], ["review-next"]):
            with self.subTest(mode=mode[0]):
                result = self.run_command([str(self.usage_log), *mode], "")

                self.assertNotEqual(result.returncode, 0)
                self.assertIn(IMPORT_ERROR, result.stderr)


if __name__ == "__main__":
    unittest.main()
