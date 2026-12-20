import importlib
import sys
import unittest
from datetime import date
from pathlib import Path

from summary_test_support import rule_check, session, skill

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
rules = importlib.import_module("usage_log.rules")
summary = importlib.import_module("usage_log.summary")

AGENTS = ("claude", "codex", "agy", "opencode")
WINDOW = (date(2026, 12, 1), date(2026, 12, 19))
UNWIRED = rules.Rule("tone-1", "Be concise.", "prose-only", False)
WIRED = rules.Rule("extreme-programming-defaults-6", "DRY", "habit-hooks", True)


def render(events, rule_table=(UNWIRED,)):
    tracked = summary.Tracked(AGENTS, list(rule_table))
    return summary.render(events, summary.Window(*WINDOW), "a", tracked)


def section_lines(markdown: str, heading: str) -> list[str]:
    section = markdown.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    return [line for line in section.splitlines() if line]


def table_rows(markdown: str, heading: str) -> list[list[str]]:
    lines = [line for line in section_lines(markdown, heading) if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


def notes(markdown: str, heading: str) -> list[str]:
    return [
        line for line in section_lines(markdown, heading) if not line.startswith("|")
    ]


class RenderTests(unittest.TestCase):
    def test_render_counts_uses_by_agent_skill_and_invoked_by(self):
        events = [
            skill("claude", "s1", "pstack:correct", "model"),
            skill("claude", "s1", "pstack:correct", "user"),
            skill("claude", "s2", "pstack:correct", "model"),
            skill("codex", "s3", "pstack:correct", "model"),
            skill("codex", "s3", "deslop", ""),
        ]

        rows = table_rows(render(events), "Skills")

        self.assertEqual(
            rows,
            [
                ["claude", "pstack:correct", "model", "2", "2"],
                ["claude", "pstack:correct", "user", "1", "1"],
                ["codex", "deslop", "unknown", "1", "1"],
                ["codex", "pstack:correct", "model", "1", "1"],
            ],
        )

    def test_sessions_with_any_use_counts_distinct_tokens(self):
        events = [skill("claude", "s1", "pstack:swarm", "model")] * 5

        rows = table_rows(render(events), "Skills")

        self.assertEqual(rows, [["claude", "pstack:swarm", "model", "5", "1"]])

    def test_render_leaves_out_events_outside_the_window(self):
        events = [
            skill("claude", "s1", "pstack:swarm", "model", when="2026-11-30"),
            skill("claude", "s1", "pstack:swarm", "model", when="2026-12-20"),
            session("claude", "s1", when="2026-12-20"),
        ]

        markdown = render(events)

        self.assertEqual(table_rows(markdown, "Skills"), [])
        self.assertIn(["claude", "not measured"], table_rows(markdown, "Sessions"))

    def test_agent_without_sessions_is_not_measured(self):
        events = [session("claude", "s1"), session("claude", "s2")]

        rows = table_rows(render(events), "Sessions")

        self.assertEqual(
            rows,
            [
                ["claude", "2"],
                ["codex", "not measured"],
                ["agy", "not measured"],
                ["opencode", "not measured"],
            ],
        )

    def test_sessions_note_each_agent_whose_count_includes_subagents(self):
        tracked = summary.Tracked(AGENTS, [UNWIRED], frozenset({"codex", "agy"}))

        markdown = summary.render([], summary.Window(*WINDOW), "a", tracked)

        self.assertEqual(
            notes(markdown, "Sessions"),
            [
                "codex sessions include subagents: its payload cannot tell them apart.",
                "agy sessions include subagents: its payload cannot tell them apart.",
            ],
        )

    def test_installed_agents_note_subagents_only_for_codex(self):
        markdown = summary.render(
            [], summary.Window(*WINDOW), "a", summary.Tracked.installed()
        )

        self.assertEqual(
            notes(markdown, "Sessions"),
            ["codex sessions include subagents: its payload cannot tell them apart."],
        )

    def test_unwired_rule_shows_not_wired(self):
        events = [rule_check(WIRED.id), rule_check(WIRED.id), rule_check(UNWIRED.id)]

        rows = table_rows(render(events, [UNWIRED, WIRED]), "Rule checks")

        self.assertEqual(
            rows,
            [
                ["tone-1", "prose-only", "not wired"],
                ["extreme-programming-defaults-6", "habit-hooks", "2"],
            ],
        )

    def test_summary_body_has_no_paths(self):
        events = [
            session("claude", "s1"),
            skill("claude", "s1", "pstack:correct", "model"),
            skill("agy", "s4", "superpowers:brainstorming", "subagent"),
            rule_check(WIRED.id),
        ]

        markdown = render(events, [UNWIRED, WIRED])

        self.assertNotIn("/", markdown)
        self.assertIn("2026-12-01 to 2026-12-19", markdown)


if __name__ == "__main__":
    unittest.main()
