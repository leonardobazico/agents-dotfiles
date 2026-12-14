import dataclasses
import unittest

import support  # noqa: F401
from apply_fixture import ApplyFixture
from decisions import Decision, validate

PRIVATE_CATEGORIES = ("personal", "cross-repo-preference")


class ValidationTests(ApplyFixture):
    def validation_errors(self, *entries: Decision, store: str = "stealth"):
        return validate(list(entries), self.inventory, store)

    def test_unanswered_ask_entries_fail_validation(self):
        self.assertEqual(
            self.validation_errors(self.decision(decision="ask-agents-md")),
            [f"{self.entry_id}: unanswered ask-agents-md"],
        )

    def test_personal_and_cross_repo_entries_cannot_go_into_a_shared_store(self):
        for category in PRIVATE_CATEGORIES:
            with self.subTest(category=category):
                self.assertEqual(
                    self.validation_errors(
                        self.decision(category=category), store="shared"
                    ),
                    [f"{self.entry_id}: {category} cannot go into a shared store"],
                )

    def test_personal_entry_goes_into_a_stealth_store(self):
        self.assertEqual(self.validation_errors(self.decision(category="personal")), [])

    def test_remember_without_a_store_fails_validation(self):
        self.assertEqual(
            self.validation_errors(self.decision(), store="none"),
            [f"{self.entry_id}: this repo has no beads store"],
        )

    def test_unknown_decision_and_category_fail_validation(self):
        self.assertEqual(
            self.validation_errors(self.decision(decision="dorp")),
            [f"{self.entry_id}: unknown decision dorp"],
        )
        self.assertEqual(
            self.validation_errors(self.decision(category="misc")),
            [f"{self.entry_id}: unknown category misc"],
        )

    def test_remember_without_key_fails_validation(self):
        self.assertEqual(
            self.validation_errors(self.decision(key=None)),
            [f"{self.entry_id}: remember needs key and text"],
        )

    def test_an_entry_listed_twice_fails_validation(self):
        self.assertEqual(
            self.validation_errors(
                self.decision(decision="keep"), self.decision(decision="drop")
            ),
            [f"{self.entry_id}: listed more than once"],
        )

    def test_duplicate_key_fails_validation(self):
        duplicate = dataclasses.replace(self.decision(), id="second.md")
        self.inventory["second.md"] = self.inventory[self.entry_id]
        self.assertEqual(
            self.validation_errors(self.decision(), duplicate),
            [f"second.md: duplicates key of {self.entry_id}"],
        )


if __name__ == "__main__":
    unittest.main()
