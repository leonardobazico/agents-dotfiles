import unittest

import support  # noqa: F401
from apply import apply
from beads_store import BeadsStore
from decisions import Decision
from discover import collect_inventory
from support import (
    add_beads_store,
    make_claude_memory_dir,
    make_repo,
    make_temporary_directory,
)


class ApplyFixture(unittest.TestCase):
    def setUp(self):
        self.home = make_temporary_directory(self)
        self.repo = make_repo(self.home / "proj")
        directory = make_claude_memory_dir(self.home, self.repo)
        self.source = directory / "note.md"
        self.source.write_text("Body text.\n")
        self.inventory = {e.id: e for e in collect_inventory(self.home, self.repo)}
        self.entry_id = next(iter(self.inventory))

    def add_store(self, stealth: bool = True):
        add_beads_store(self.repo, stealth)

    def decision(self, **overrides) -> Decision:
        fields = {
            "id": self.entry_id,
            "category": "project-fact",
            "decision": "remember",
            "key": "note",
            "text": "final text",
        }
        return Decision(**{**fields, **overrides})

    def run_apply(self, entries, store=None):
        store = store or BeadsStore.create_null(self.repo)
        return apply(entries, self.inventory, store), store
