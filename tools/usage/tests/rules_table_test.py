import importlib
import sys
import tempfile
import unittest
from pathlib import Path

from usage_test_support import REPO, USAGE_OFF_VARIABLE, UsageHomeTestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
rules = importlib.import_module("usage_log.rules")

RULES_TABLE = REPO / "tools/usage/agents-md-rules.tsv"
GLOBAL_AGENTS_MD = REPO / "shared/agents-md/AGENTS.md"
HEADER = "id\tquote\tenforcer\treports-firing\n"
SAMPLE_AGENTS_MD = "\n".join(
    [
        "# Sample",
        "",
        "- Keep it short and",
        "  readable.",
        "- Keep tests honest.",
        "",
        "1. Number one rule.",
        "",
        "```markdown",
        "- Not a rule inside a fence.",
        "```",
        "",
        "Closing paragraph.",
    ]
)


def sample_rule(rule_id: str, quote: str) -> object:
    return rules.Rule(rule_id, quote, "prose-only", False)


class RulesTableTests(unittest.TestCase):
    def setUp(self):
        self.table = rules.load(RULES_TABLE)
        self.bullets = rules.bullets(GLOBAL_AGENTS_MD.read_text())

    def test_every_quote_matches_exactly_one_bullet(self):
        self.assertEqual(rules.quote_problems(self.table, self.bullets), [])

    def test_every_bullet_has_a_row(self):
        self.assertEqual(rules.bullet_problems(self.table, self.bullets), [])

    def test_reports_firing_is_yes_or_no(self):
        raw_rows = RULES_TABLE.read_text().splitlines()[1:]

        for row in raw_rows:
            with self.subTest(row=row.split("\t")[0]):
                self.assertIn(row.split("\t")[3], ("yes", "no"))

    def test_ids_are_unique_and_match_pattern(self):
        ids = [rule.id for rule in self.table]

        self.assertEqual(len(ids), len(set(ids)))
        for rule_id in ids:
            with self.subTest(rule_id=rule_id):
                self.assertRegex(rule_id, r"^[a-z0-9-]+$")


class RulesDriftTests(unittest.TestCase):
    def test_bullets_join_continuations_and_skip_fences(self):
        self.assertEqual(
            rules.bullets(SAMPLE_AGENTS_MD),
            [
                "- Keep it short and readable.",
                "- Keep tests honest.",
                "1. Number one rule.",
            ],
        )

    def test_problems_name_a_row_whose_quote_drifted(self):
        table = [
            sample_rule("sample-1", "short and readable"),
            sample_rule("sample-2", "Keep"),
            sample_rule("sample-3", "Number one rule."),
            sample_rule("sample-4", "no longer here"),
        ]

        found = rules.problems(table, SAMPLE_AGENTS_MD)

        self.assertEqual(len(found), 2)
        self.assertIn("sample-2", found[0])
        self.assertIn("sample-4", found[1])

    def test_problems_quote_a_bullet_without_a_row(self):
        table = [sample_rule("sample-1", "short and readable")]

        found = rules.problems(table, SAMPLE_AGENTS_MD)

        self.assertEqual(len(found), 2)
        self.assertIn("- Keep tests honest.", found[0])
        self.assertIn("1. Number one rule.", found[1])

    def test_load_rejects_a_reports_firing_value_other_than_yes_or_no(self):
        with tempfile.TemporaryDirectory() as directory:
            table = Path(directory) / "rules.tsv"
            table.write_text(HEADER + "tone-1\tBe concise.\tprose-only\tmaybe\n")

            with self.assertRaises(ValueError):
                rules.load(table)

    def test_load_reads_reports_firing_as_a_boolean(self):
        with tempfile.TemporaryDirectory() as directory:
            table = Path(directory) / "rules.tsv"
            table.write_text(HEADER + "tone-1\tBe concise.\tprose-only\tyes\n")

            self.assertEqual(
                rules.load(table),
                [rules.Rule("tone-1", "Be concise.", "prose-only", True)],
            )


class RuleCheckTests(UsageHomeTestCase):
    def run_rule_check(self, *arguments: str, **extra_env: str):
        command = [str(self.usage_log), "rule-check", *arguments]
        return self.run_command(command, "", **extra_env)

    def test_rule_check_logs_known_rule_id(self):
        result = self.run_rule_check("tone-1")

        self.assert_silent_success(result)
        [line] = self.log_lines()
        fields = line.split("\t")
        self.assertEqual(fields[1], self.machine_id())
        self.assertEqual(fields[2:], ["", "", "rule-check", "tone-1", ""])

    def test_rule_check_drops_unknown_id(self):
        result = self.run_rule_check("no-such-rule")

        self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])

    def test_rule_check_drops_a_missing_id(self):
        result = self.run_rule_check()

        self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])

    def test_rule_check_is_off_with_the_usage_off_variable(self):
        result = self.run_rule_check("tone-1", **{USAGE_OFF_VARIABLE: "1"})

        self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])


if __name__ == "__main__":
    unittest.main()
