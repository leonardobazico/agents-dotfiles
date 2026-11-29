import json
import re
import shlex
import subprocess
import unittest
from pathlib import Path

from cli_test_support import (
    CliWrapperTestCase,
    fake_cli_environment,
    install_recording_cli,
)

SKILL_DIRECTORY = Path(__file__).resolve().parents[2]


def read_documented_command():
    skill_text = (SKILL_DIRECTORY / "SKILL.md").read_text(encoding="utf-8")
    example = re.search(r"```bash\n(.*?)```", skill_text, re.DOTALL).group(1)
    command = example.replace("\\\n", " ").replace("<skill-dir>", str(SKILL_DIRECTORY))
    return shlex.split(command)


class DocumentedCommandTests(CliWrapperTestCase):
    def test_documented_command_runs_reviewer_in_caller_directory(self):
        install_recording_cli(self.bin_dir, "codex")
        repository = self.bin_dir / "repository"
        repository.mkdir()
        env = fake_cli_environment(self.bin_dir, self.environment)

        result = subprocess.run(
            read_documented_command(),
            capture_output=True,
            text=True,
            env=env,
            cwd=repository,
            timeout=5,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["cwd"], str(repository.resolve()))


class SkillDocumentationTests(unittest.TestCase):
    def test_skill_documents_review_dispatcher(self):
        skill_text = (SKILL_DIRECTORY / "SKILL.md").read_text(encoding="utf-8")

        self.assertIn("127", skill_text)
        self.assertNotIn("<RELEVANT_PATHS>", skill_text)
        self.assertNotIn("## Prompt Passing", skill_text)


if __name__ == "__main__":
    unittest.main()
