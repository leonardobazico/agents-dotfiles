import os
import unittest

from opencode_test_support import (
    OPENCODE_SKILLS,
    RELATIVE_READ,
    SESSION_START,
    SKILL_CALL,
    SKILL_MD_READ,
    SUBAGENT_SESSION_START,
    SUBAGENT_SKILL_CALL,
    SUBAGENT_SKILL_MD_READ,
    UNLISTED_SKILL,
    OpenCodeTestCase,
    calling_skill,
    reading,
)
from usage_test_support import PLUGIN_SKILLS, REPO_SKILL, USAGE_OFF_VARIABLE

FIXTURES = [
    SESSION_START,
    SUBAGENT_SESSION_START,
    SKILL_CALL,
    SUBAGENT_SKILL_CALL,
    SKILL_MD_READ,
    RELATIVE_READ,
    SUBAGENT_SKILL_MD_READ,
]
SUPERPOWERS_CACHE = next(path for path in PLUGIN_SKILLS if path.startswith(".cache"))


class OpenCodeHookTests(OpenCodeTestCase):
    def test_opencode_always_exits_silently(self):
        for payload in [*FIXTURES, "", "not json", "[]", '{"event": 7}']:
            with self.subTest(payload=str(payload)[:40]):
                self.assert_silent_success(self.run_opencode(payload))

    def test_opencode_logs_nothing_when_logging_is_off(self):
        self.run_opencode(SESSION_START, **{USAGE_OFF_VARIABLE: "1"})

        self.assertEqual(self.log_lines(), [])

    def test_opencode_session_logs_session(self):
        self.run_opencode(SESSION_START)

        [line] = self.log_lines()
        self.assertEqual(line.split("\t")[2], "opencode")
        self.assertEqual(self.logged(), [["session", "", ""]])
        self.assertNotIn(SESSION_START["sessionID"], line)

    def test_opencode_subagent_session_is_not_a_session(self):
        self.run_opencode(SUBAGENT_SESSION_START)

        self.assertEqual(self.log_lines(), [])

    def test_opencode_skill_tool_logs_pstack_name(self):
        self.run_opencode(calling_skill("correct"))

        self.assertEqual(self.logged(), [["skill", "pstack:correct", "model"]])

    def test_opencode_repo_skill_stays_bare(self):
        stowed = self.home / OPENCODE_SKILLS / "stowed"
        stowed.parent.mkdir(parents=True, exist_ok=True)
        stowed.symlink_to(self.repo / "shared/skills" / REPO_SKILL)

        self.run_opencode(calling_skill(REPO_SKILL))
        self.run_opencode(reading(stowed / "SKILL.md"))

        self.assertEqual(
            self.logged(),
            [["skill", REPO_SKILL, "model"], ["skill", REPO_SKILL, "model"]],
        )

    def test_opencode_superpowers_skill_logs_prefixed_name(self):
        cache_skill_md = self.home / SUPERPOWERS_CACHE / "skills/brainstorming/SKILL.md"

        self.run_opencode(calling_skill("brainstorming"))
        self.run_opencode(reading(cache_skill_md))

        name = ["skill", "superpowers:brainstorming", "model"]
        self.assertEqual(self.logged(), [name, name])

    def test_opencode_unlisted_skill_is_dropped(self):
        for payload in (
            calling_skill(UNLISTED_SKILL),
            calling_skill("swarm"),
            reading(self.opencode_skill_md(UNLISTED_SKILL)),
        ):
            with self.subTest(payload=payload["args"]):
                self.run_opencode(payload)

                self.assertEqual(self.log_lines(), [])

    def test_opencode_read_of_skill_md_logs(self):
        self.run_opencode(reading(self.opencode_skill_md("poteto-mode")))

        self.assertEqual(self.logged(), [["skill", "pstack:poteto-mode", "model"]])

    def test_opencode_relative_read_resolves_against_the_directory(self):
        skill_md = self.opencode_skill_md()
        relative = os.path.relpath(skill_md, self.home)

        self.run_opencode({**reading(relative), "directory": str(self.home)})

        self.assertEqual(self.logged(), [["skill", "pstack:correct", "model"]])

    def test_opencode_subagent_load_logs_subagent_in_the_parent_session(self):
        self.run_opencode(SESSION_START)
        self.run_opencode(calling_skill("correct", SUBAGENT_SKILL_CALL))
        self.run_opencode(reading(self.opencode_skill_md(), SUBAGENT_SKILL_MD_READ))

        self.assertEqual(
            self.logged(),
            [
                ["session", "", ""],
                ["skill", "pstack:correct", "subagent"],
                ["skill", "pstack:correct", "subagent"],
            ],
        )
        self.assertEqual(len({line.split("\t")[3] for line in self.log_lines()}), 1)

    def test_opencode_other_reads_and_tools_are_dropped(self):
        for payload in (
            reading(self.home / ".config/opencode/pstack/README.md"),
            {**SKILL_CALL, "tool": "shell", "args": {"command": "ls"}},
            {**SKILL_CALL, "event": "tool.execute.before"},
        ):
            with self.subTest(payload=payload):
                self.assert_silent_success(self.run_opencode(payload))
                self.assertEqual(self.log_lines(), [])


if __name__ == "__main__":
    unittest.main()
