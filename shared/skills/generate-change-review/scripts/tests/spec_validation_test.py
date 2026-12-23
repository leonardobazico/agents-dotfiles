import unittest

import support
from git_scope import TargetSpec, collect_changes
from spec_validation import SpecValidationError, build_report_payload


class SpecValidationTests(unittest.TestCase):
    def _sample_changes(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "svc", initial_branch="develop")
        support.write_and_commit(repo, {"a.py": "1\n", "b.py": "1\n"}, "init")
        support.write_and_commit(repo, {"a.py": "2\n", "b.py": "2\n"}, "edit")
        return collect_changes(repo, TargetSpec(mode="range", rev="HEAD~1..HEAD"))

    def _base_spec(self) -> dict:
        return {
            "title": "Test",
            "steps": [
                {
                    "id": "s1",
                    "title": "Step 1",
                    "why": "Changed a and b",
                    "files": ["a.py", "b.py"],
                }
            ],
            "verifications": [],
        }

    def test_rejects_duplicate_step_ids_and_non_list_files(self):
        changes = self._sample_changes()
        dup_steps = {
            "steps": [
                {"id": "s1", "title": "A", "why": "x", "files": ["a.py"]},
                {"id": "s1", "title": "B", "why": "y", "files": ["b.py"]},
            ]
        }
        str_files = {"steps": [{"id": "s1", "title": "A", "why": "x", "files": "a.py"}]}

        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, dup_steps, regenerate_cmd="cmd")
        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, str_files, regenerate_cmd="cmd")

    def test_rejects_invalid_css_color(self):
        changes = self._sample_changes()
        spec = self._base_spec()
        spec["steps"][0]["color"] = "red;background:url(javascript:alert(1))"

        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, spec, regenerate_cmd="cmd")

    def test_rejects_duplicate_verification_id_and_unknown_step_id(self):
        changes = self._sample_changes()
        item = {
            "id": "v1",
            "tier": "must-run",
            "stepId": "s1",
            "title": "Check",
            "why": "Need it",
            "who": "You",
            "command": "echo ok",
            "expected": "ok",
        }
        spec_dup = {**self._base_spec(), "verifications": [item, dict(item)]}
        spec_bad_step = {
            **self._base_spec(),
            "verifications": [{**item, "stepId": "does-not-exist"}],
        }

        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, spec_dup, regenerate_cmd="cmd")
        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, spec_bad_step, regenerate_cmd="cmd")

    def test_rejects_missing_or_duplicate_ruling_and_deferred_ids(self):
        changes = self._sample_changes()
        bad_rulings = {
            **self._base_spec(),
            "rulings": [{"decision": "x", "costIfWrong": "y"}],
        }
        dup_deferred = {
            **self._base_spec(),
            "deferred": [{"id": "d1", "text": "a"}, {"id": "d1", "text": "b"}],
        }

        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, bad_rulings, regenerate_cmd="cmd")
        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, dup_deferred, regenerate_cmd="cmd")

    def test_rejects_mismatched_snapshot_id_when_pinned(self):
        changes = self._sample_changes()
        spec = {**self._base_spec(), "snapshotId": "000000000000"}

        with self.assertRaises(SpecValidationError):
            build_report_payload(changes, spec, regenerate_cmd="cmd")


if __name__ == "__main__":
    unittest.main()
