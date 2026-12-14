import shutil
import unittest

import support  # noqa: F401
from apply_fixture import ApplyFixture
from beads_store import BeadsStore


class DifferingRecallStore(BeadsStore):
    def recall(self, _key: str) -> str | None:
        return "something else" if self.track_writes() else None


class ApplyTests(ApplyFixture):
    def test_remember_writes_reads_back_then_deletes_source(self):
        report, store = self.run_apply([self.decision()])
        self.assertEqual(store.recall("note"), "final text")
        self.assertEqual(store.track_writes(), [("remember", "note", "final text")])
        self.assertFalse(self.source.exists())
        self.assertEqual(report.applied, [self.entry_id])

    def test_source_kept_when_read_back_differs(self):
        store = DifferingRecallStore.create_null(self.repo)
        report, _ = self.run_apply([self.decision()], store)
        self.assertTrue(self.source.exists())
        self.assertEqual(report.errors, [self.entry_id])

    def test_rerun_after_partial_apply_does_not_rewrite(self):
        store = BeadsStore.create_null(self.repo, {"note": "final text"})
        report, _ = self.run_apply([self.decision()], store)
        self.assertEqual(store.track_writes(), [])
        self.assertFalse(self.source.exists())
        self.assertEqual(report.applied, [self.entry_id])

    def test_unknown_decision_keeps_source(self):
        report, _ = self.run_apply([self.decision(decision="dorp")])
        self.assertTrue(self.source.exists())
        self.assertEqual(report.errors, [self.entry_id])

    def test_existing_different_text_is_error_and_source_kept(self):
        store = BeadsStore.create_null(self.repo, {"note": "older text"})
        report, _ = self.run_apply([self.decision()], store)
        self.assertEqual(store.track_writes(), [])
        self.assertTrue(self.source.exists())
        self.assertEqual(report.errors, [self.entry_id])

    def test_source_removal_failure_is_error_and_run_continues(self):
        shutil.rmtree(self.home / ".claude")
        report, _ = self.run_apply([self.decision(), self.decision(id="x")])
        self.assertEqual(report.errors, [self.entry_id])
        self.assertEqual(report.skipped, ["x"])

    def test_unknown_id_is_skipped_and_reported(self):
        report, store = self.run_apply([self.decision(id="gone.md")])
        self.assertEqual(report.skipped, ["gone.md"])
        self.assertEqual(store.track_writes(), [])
        self.assertTrue(self.source.exists())

    def test_drop_removes_source_and_keep_leaves_it(self):
        report, _ = self.run_apply([self.decision(decision="keep")])
        self.assertEqual(report.kept, [self.entry_id])
        self.assertTrue(self.source.exists())
        report, _ = self.run_apply([self.decision(decision="drop")])
        self.assertEqual(report.applied, [self.entry_id])
        self.assertFalse(self.source.exists())


if __name__ == "__main__":
    unittest.main()
