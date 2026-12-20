import os
import tempfile
import unittest
from pathlib import Path

from codex_evals_support import codex_agent, recorded_trace


class CodexAgentTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)

    def write(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_without_skill_home_hides_skills(self):
        inherited_codex_home = self.root / "inherited-codex"
        self.write(inherited_codex_home / "auth.json", "{}\n")
        self.write(inherited_codex_home / "config.toml", "\n")
        os.environ["CODEX_HOME"] = str(inherited_codex_home)
        self.addCleanup(os.environ.pop, "CODEX_HOME")
        agent = codex_agent.CodexAgent.create_null(
            [recorded_trace()], without_skill=True
        )

        agent.run("Summarize it.", self.root)

        run = agent.track_runs()[0]
        home = Path(run["home"])
        self.assertIn(".codex/auth.json", run["home_files"])
        self.assertIn(".codex/config.toml", run["home_files"])
        self.assertFalse(any(f.startswith(".agents") for f in run["home_files"]))
        self.assertEqual(run["codex_home"], str(home / ".codex"))
        self.assertFalse(home.exists())

    def test_codex_runs_with_usage_logging_off(self):
        for without_skill in (False, True):
            with self.subTest(without_skill=without_skill):
                agent = codex_agent.CodexAgent.create_null(
                    [recorded_trace()], without_skill=without_skill
                )

                agent.run("Summarize it.", self.root)

                [launch] = agent.process.track_launches()
                self.assertEqual(launch.env["AGENTS_DOTFILES_USAGE_OFF"], "1")


if __name__ == "__main__":
    unittest.main()
