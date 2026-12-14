import unittest
from pathlib import Path

import support  # noqa: F401
from sources import claude
from support import (
    claude_project_name,
    make_claude_memory_dir,
    make_repo,
    make_temporary_directory,
)

FRONTMATTER_FILE = "\n".join(
    [
        "---",
        "name: no-trailers",
        'description: "never add trailers"',
        "metadata:",
        "\u0020 node_type: memory",
        "\u0020 type: feedback",
        "---",
        "",
        "Body text.",
        "",
    ]
)


class ClaudeSourceTests(unittest.TestCase):
    def setUp(self):
        self.home = make_temporary_directory(self)
        self.repo = make_repo(self.home / "my-project")
        self.memory_dir = make_claude_memory_dir(self.home, self.repo)

    def test_lists_every_memory_file_except_the_index(self):
        (self.memory_dir / "MEMORY.md").write_text("- [A](a.md) - hook\n")
        (self.memory_dir / "a.md").write_text("a")
        (self.memory_dir / "b.md").write_text("b")

        entries = claude.discover(self.home, self.repo)

        self.assertEqual(["a.md", "b.md"], [entry.id for entry in entries])
        self.assertEqual(self.memory_dir / "a.md", entries[0].source_path)

    def test_reads_frontmatter_into_metadata(self):
        (self.memory_dir / "f.md").write_text(FRONTMATTER_FILE)

        entry = claude.discover(self.home, self.repo)[0]

        self.assertEqual(
            {
                "name": "no-trailers",
                "description": "never add trailers",
                "node_type": "memory",
                "type": "feedback",
            },
            entry.metadata,
        )
        self.assertEqual("Body text.", entry.text.strip())

    def test_keeps_file_without_frontmatter(self):
        (self.memory_dir / "p.md").write_text("just text\n")

        entry = claude.discover(self.home, self.repo)[0]

        self.assertEqual({}, entry.metadata)
        self.assertEqual("just text\n", entry.text)

    def test_encodes_every_non_alphanumeric_character_as_a_hyphen(self):
        encoded = claude_project_name(Path("/a/my_proj.v2"))

        self.assertEqual("-a-my-proj-v2", encoded)

    def test_all_frontmatter_keys_are_kept(self):
        (self.memory_dir / "o.md").write_text(
            "---\nname: n\nmetadata:\n  originSessionId: abc\n---\nbody\n"
        )
        entry = claude.discover(self.home, self.repo)[0]
        self.assertEqual({"name": "n", "originSessionId": "abc"}, entry.metadata)

    def test_broken_frontmatter_keeps_whole_file_as_text(self):
        content = "---\nname: n\n\nfolded line\n---\nbody\n"
        (self.memory_dir / "b.md").write_text(content)
        entry = claude.discover(self.home, self.repo)[0]
        self.assertEqual({}, entry.metadata)
        self.assertEqual(content, entry.text)

    def discover_entry_for_a_with_sibling_b(self):
        (self.memory_dir / "a.md").write_text("a")
        (self.memory_dir / "b.md").write_text("b")
        entries = claude.discover(self.home, self.repo)
        return next(e for e in entries if e.source_path.name == "a.md")

    def test_remove_source_ignores_links_inside_hook_text(self):
        index = self.memory_dir / "MEMORY.md"
        index.write_text(
            "- [B](b.md) \u2014 see [a](a.md) too\n- [A](./a.md) \u2014 hook\n"
        )
        entry = self.discover_entry_for_a_with_sibling_b()

        claude.remove_source(entry)

        self.assertEqual("- [B](b.md) \u2014 see [a](a.md) too\n", index.read_text())

    def test_remove_source_without_index(self):
        (self.memory_dir / "a.md").write_text("a")
        entry = claude.discover(self.home, self.repo)[0]
        claude.remove_source(entry)
        self.assertFalse((self.memory_dir / "a.md").exists())

    def test_remove_source_deletes_file_and_index_line(self):
        index = self.memory_dir / "MEMORY.md"
        index.write_text("- [A](a.md) — hook a\n- [B](b.md) — hook b\n")
        entry = self.discover_entry_for_a_with_sibling_b()

        claude.remove_source(entry)

        self.assertFalse((self.memory_dir / "a.md").exists())
        self.assertEqual("- [B](b.md) — hook b\n", index.read_text())
        self.assertTrue((self.memory_dir / "b.md").exists())


if __name__ == "__main__":
    unittest.main()
