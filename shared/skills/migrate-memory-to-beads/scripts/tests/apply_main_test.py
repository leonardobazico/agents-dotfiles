import contextlib
import dataclasses
import io
import json
import unittest
from pathlib import Path

import support  # noqa: F401
from apply import main
from apply_fixture import ApplyFixture
from beads_store import BeadsStore
from decisions import Decision


class MainTests(ApplyFixture):
    def write_decisions(self, entries: list[Decision]) -> Path:
        path = self.home / "decisions.json"
        document = {"entries": [dataclasses.asdict(entry) for entry in entries]}
        path.write_text(json.dumps(document))
        return path

    def run_main(
        self, entries: list[Decision], memories: dict[str, str] | None = None
    ) -> tuple[int, dict[Path, BeadsStore], str, str]:
        stores: dict[Path, BeadsStore] = {}

        def factory(repo: Path) -> BeadsStore:
            return stores.setdefault(repo, BeadsStore.create_null(repo, memories))

        argv = [str(self.write_decisions(entries)), "--home", str(self.home)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*argv, "--repo", str(self.repo)], factory)
        return code, stores, out.getvalue(), err.getvalue()

    def test_applies_to_this_repos_store_only(self):
        self.add_store()
        code, stores, out, _ = self.run_main([self.decision()])
        self.assertEqual(code, 0)
        self.assertFalse(self.source.exists())
        self.assertEqual(list(stores), [self.repo])
        self.assertEqual(
            stores[self.repo].track_writes(), [("remember", "note", "final text")]
        )
        self.assertEqual(
            json.loads(out),
            {"applied": [self.entry_id], "skipped": [], "kept": [], "errors": []},
        )

    def test_main_with_invalid_decisions_writes_nothing(self):
        self.add_store()
        code, stores, out, err = self.run_main(
            [self.decision(decision="ask-agents-md")]
        )
        self.assertEqual(code, 1)
        self.assertTrue(self.source.exists())
        self.assertEqual(stores, {})
        self.assertEqual(out, "")
        self.assertIn("unanswered ask-agents-md", err)

    def test_main_exits_one_when_target_key_holds_other_text(self):
        self.add_store()
        code, _, out, _ = self.run_main([self.decision()], {"note": "older text"})
        self.assertEqual(code, 1)
        self.assertTrue(self.source.exists())
        self.assertEqual(json.loads(out)["errors"], [self.entry_id])


if __name__ == "__main__":
    unittest.main()
