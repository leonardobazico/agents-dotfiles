import json
import unittest
from datetime import date

from usage_test_support import (
    REPO,
    UsageHomeTestCase,
    committed_usage_hooks,
    read_fixture,
)

SESSION_START = read_fixture("claude", "session_start")
SKILL_CALL = read_fixture("claude", "post_tool_use_skill")
SUBAGENT_SKILL_CALL = read_fixture("claude", "post_tool_use_skill_subagent")
HOOK_COMMAND = (
    '[ -x "$HOME/.local/bin/usage-log" ] || exit 0; "$HOME/.local/bin/usage-log" claude'
)


def calling_skill(skill: str) -> dict:
    return {**SKILL_CALL, "tool_input": {"skill": skill}}


def kind_name_invoked_by(line: str) -> list[str]:
    return line.split("\t")[4:]


class ClaudeHookTests(UsageHomeTestCase):
    def test_session_start_logs_one_session_line(self):
        result = self.run_claude(SESSION_START)

        self.assert_silent_success(result)
        [line] = self.log_lines()
        token = line.split("\t")[3]
        self.assertRegex(token, r"^[0-9a-f]{16}$")
        today = date.today().isoformat()
        self.assertEqual(
            line, f"{today}\t{self.machine_id()}\tclaude\t{token}\tsession\t\t"
        )

    def test_skill_tool_logs_normalized_pstack_name(self):
        result = self.run_claude(SKILL_CALL)

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(
            kind_name_invoked_by(line), ["skill", "pstack:correct", "model"]
        )

    def test_events_of_one_session_share_a_token_that_hides_the_payload(self):
        self.run_claude(SESSION_START)
        self.run_claude(SKILL_CALL)

        session_line, skill_line = self.log_lines()
        self.assertEqual(session_line.split("\t")[3], skill_line.split("\t")[3])
        for private in (SESSION_START["session_id"], SESSION_START["cwd"]):
            self.assertNotIn(private, session_line + skill_line)

    def test_skill_tool_inside_subagent_logs_subagent(self):
        result = self.run_claude(SUBAGENT_SKILL_CALL)

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(
            kind_name_invoked_by(line), ["skill", "pstack:correct", "subagent"]
        )

    def test_superpowers_and_repo_skills_are_logged(self):
        for skill in ("superpowers:brainstorming", "fake-repo-skill"):
            self.run_claude(calling_skill(skill))

        names = [kind_name_invoked_by(line)[1] for line in self.log_lines()]
        self.assertEqual(names, ["superpowers:brainstorming", "fake-repo-skill"])

    def test_unknown_skill_is_dropped(self):
        for skill in ("client-secret", "templates", "correct", "pstack:missing"):
            with self.subTest(skill=skill):
                result = self.run_claude(calling_skill(skill))

                self.assert_silent_success(result)
                self.assertEqual(self.log_lines(), [])

    def test_malformed_payloads_exit_zero_without_output(self):
        skill_as_text = {**SKILL_CALL, "tool_input": "pstack:correct"}
        payloads = ["", "not json", "{}", "[]", json.dumps(skill_as_text)]
        for payload in payloads:
            with self.subTest(payload=payload):
                result = self.run_claude(payload)

                self.assert_silent_success(result)
                self.assertEqual(self.log_lines(), [])

    def test_off_switch_disables_logging(self):
        for payload in (SESSION_START, SKILL_CALL):
            result = self.run_claude(payload, AGENTS_DOTFILES_USAGE_OFF="1")

            self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])


class CommittedClaudeHookTests(UsageHomeTestCase):
    def setUp(self):
        super().setUp()
        self.hooks = committed_usage_hooks(REPO / "harnesses/claude/settings.json")

    def test_settings_call_the_logger_on_new_sessions_and_skill_calls(self):
        self.assertEqual(
            self.hooks,
            {
                "SessionStart": ("startup|clear", HOOK_COMMAND),
                "PostToolUse": ("Skill", HOOK_COMMAND),
            },
        )

    def test_committed_hooks_log_through_the_stowed_binary(self):
        (self.home / ".local/bin").mkdir(parents=True)
        (self.home / ".local/bin/usage-log").symlink_to(self.usage_log)

        for event, payload in (
            ("SessionStart", SESSION_START),
            ("PostToolUse", SKILL_CALL),
        ):
            _, command = self.hooks[event]
            result = self.run_command(["/bin/bash", "-c", command], json.dumps(payload))

            self.assert_silent_success(result)
        kinds = [kind_name_invoked_by(line)[0] for line in self.log_lines()]
        self.assertEqual(kinds, ["session", "skill"])

    def test_committed_hooks_exit_zero_without_the_binary(self):
        for event in ("SessionStart", "PostToolUse"):
            _, command = self.hooks[event]
            result = self.run_command(["/bin/bash", "-c", command], "{}")

            self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])


if __name__ == "__main__":
    unittest.main()
