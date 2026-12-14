import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
from beads_store import BeadsError, BeadsStore


class NullStoreTests(unittest.TestCase):
    def test_recall_returns_what_was_remembered(self):
        store = BeadsStore.create_null(Path("repo"))
        store.remember("k", "text")
        self.assertEqual(store.recall("k"), "text")

    def test_recall_of_seeded_memory(self):
        store = BeadsStore.create_null(Path("repo"), {"k": "seeded"})
        self.assertEqual(store.recall("k"), "seeded")

    def test_recall_of_missing_key_is_none(self):
        store = BeadsStore.create_null(Path("repo"))
        self.assertIsNone(store.recall("missing"))

    def test_track_writes_lists_every_remember_in_order(self):
        store = BeadsStore.create_null(Path("repo"))
        store.remember("a", "one")
        store.remember("b", "two")
        self.assertEqual(
            store.track_writes(), [("remember", "a", "one"), ("remember", "b", "two")]
        )

    def test_track_writes_returns_a_copy(self):
        store = BeadsStore.create_null(Path("repo"))
        store.track_writes().append(("remember", "x", "y"))
        self.assertEqual(store.track_writes(), [])


@unittest.skipUnless(shutil.which("bd"), "bd not installed")
class RealStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "home").mkdir()
        repo = root / "repo"
        repo.mkdir()
        self.use_home_at(root / "home")
        support.run_git("init", "-q", str(repo))
        subprocess.run(
            ["bd", "init", "--stealth", "--skip-hooks", "--skip-agents"],
            cwd=repo,
            check=True,
            capture_output=True,
        )
        self.store = BeadsStore.create(repo)

    def use_home_at(self, home):
        saved = os.environ.get("HOME")
        os.environ["HOME"] = str(home)
        self.addCleanup(self.restore_home, saved)

    @staticmethod
    def restore_home(saved):
        if saved is None:
            os.environ.pop("HOME", None)
            return
        os.environ["HOME"] = saved

    def test_round_trips_awkward_text(self):
        text = 'it\'s "quoted"\n$HOME `tick`'
        self.store.remember("awkward", text)
        self.assertEqual(self.store.recall("awkward"), text)

    def test_remembers_text_starting_with_a_dash(self):
        self.store.remember("bullet", "- bullet")
        self.assertEqual(self.store.recall("bullet"), "- bullet")

    def test_recall_of_missing_key_is_none(self):
        self.assertIsNone(self.store.recall("missing"))

    def test_failing_bd_raises_error_carrying_stderr(self):
        outside_any_beads_repo = BeadsStore.create(Path(tempfile.mkdtemp()))
        with self.assertRaises(BeadsError) as raised:
            outside_any_beads_repo.remember("k", "v")
        self.assertTrue(str(raised.exception).strip())


if __name__ == "__main__":
    unittest.main()
