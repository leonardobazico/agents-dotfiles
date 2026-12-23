import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
FORBIDDEN = ("agents-dotfiles", "setup-beads", "beads-push", "beads-init")


class SkillScopeTests(unittest.TestCase):
    def test_skill_contains_no_dotfiles_or_beads_coupling(self):
        files = [
            path
            for path in SKILL_DIR.rglob("*")
            if path.suffix in (".md", ".py", ".html", ".css", ".js")
            and path != Path(__file__).resolve()
        ]
        for path in files:
            text = path.read_text(encoding="utf-8")
            for term in FORBIDDEN:
                with self.subTest(file=path.name, term=term):
                    self.assertNotIn(term, text)


if __name__ == "__main__":
    unittest.main()
