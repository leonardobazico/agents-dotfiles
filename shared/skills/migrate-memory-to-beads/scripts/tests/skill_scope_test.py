import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
DOTFILES_NAMES = ("agents-dotfiles", "setup-beads", "beads-push")


class SkillScopeTests(unittest.TestCase):
    def test_nothing_in_the_skill_names_the_dotfiles(self):
        files = [
            path
            for path in SKILL.rglob("*")
            if path.suffix in (".md", ".py") and path != Path(__file__).resolve()
        ]
        for path in files:
            for name in DOTFILES_NAMES:
                with self.subTest(file=path.name, name=name):
                    self.assertNotIn(name, path.read_text())


if __name__ == "__main__":
    unittest.main()
