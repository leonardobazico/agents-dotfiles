import json
import unittest
from datetime import date

from claude_test_support import (
    FOREIGN_SKILL_READ,
    MID_SENTENCE_PROMPT,
    PSTACK_SKILLS,
    SESSION_START,
    SKILL_CALL,
    SKILL_READ,
    SLASH_PROMPT,
    SUBAGENT_SKILL_CALL,
    calling_skill,
    kind_name_invoked_by,
    reading,
)
from usage_test_support import (
    REPO,
    REPO_SKILL,
    UsageHomeTestCase,
    committed_usage_hooks,
)

HOOK_COMMAND = (
    '[ -x "$HOME/.local/bin/usage-log" ] || exit 0; "$HOME/.local/bin/usage-log" claude'
)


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

    def test_read_of_pstack_skill_md_logs_model(self):
        result = self.run_claude(
            reading(self.home / PSTACK_SKILLS / "correct/SKILL.md")
        )

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(
            kind_name_invoked_by(line), ["skill", "pstack:correct", "model"]
        )

    def test_read_of_repo_skill_through_stowed_link_logs_bare_name(self):
        stowed = self.home / ".claude/skills"
        stowed.mkdir(parents=True)
        (stowed / REPO_SKILL).symlink_to(self.repo / "shared/skills" / REPO_SKILL)

        self.run_claude(reading(stowed / REPO_SKILL / "SKILL.md"))

        [line] = self.log_lines()
        self.assertEqual(kind_name_invoked_by(line), ["skill", REPO_SKILL, "model"])

    def test_read_of_foreign_skill_md_is_dropped(self):
        payloads = [
            FOREIGN_SKILL_READ,
            reading(f"/work/client/.agents/skills/{REPO_SKILL}/SKILL.md"),
            reading(self.home / PSTACK_SKILLS / "correct/README.md"),
            reading(self.repo / "shared/skills/templates/SKILL.md"),
        ]
        for payload in payloads:
            with self.subTest(path=payload["tool_input"]["file_path"]):
                result = self.run_claude(payload)

                self.assert_silent_success(result)
                self.assertEqual(self.log_lines(), [])

    def test_malformed_payloads_exit_zero_without_output(self):
        skill_as_text = {**SKILL_CALL, "tool_input": "pstack:correct"}
        prompt_as_list = {**SLASH_PROMPT, "prompt": ["/pstack:correct"]}
        read_as_text = {**SKILL_READ, "tool_input": "SKILL.md"}
        payloads = [
            "",
            "not json",
            "{}",
            "[]",
            json.dumps(skill_as_text),
            json.dumps(prompt_as_list),
            json.dumps(read_as_text),
        ]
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
                "UserPromptSubmit": ("", HOOK_COMMAND),
                "PostToolUse": ("Skill|Read", HOOK_COMMAND),
            },
        )

    def test_committed_hooks_log_through_the_stowed_binary(self):
        (self.home / ".local/bin").mkdir(parents=True)
        (self.home / ".local/bin/usage-log").symlink_to(self.usage_log)

        for event, payload in (
            ("SessionStart", SESSION_START),
            ("UserPromptSubmit", MID_SENTENCE_PROMPT),
            ("PostToolUse", SKILL_CALL),
            ("PostToolUse", reading(self.home / PSTACK_SKILLS / "swarm/SKILL.md")),
        ):
            _, command = self.hooks[event]
            result = self.run_command(["/bin/bash", "-c", command], json.dumps(payload))

            self.assert_silent_success(result)
        lines = [kind_name_invoked_by(line) for line in self.log_lines()]
        self.assertEqual(
            lines,
            [
                ["session", "", ""],
                ["skill", "pstack:swarm", "user"],
                ["skill", "pstack:correct", "model"],
            ],
        )

    def test_committed_hooks_exit_zero_without_the_binary(self):
        for event in ("SessionStart", "UserPromptSubmit", "PostToolUse"):
            _, command = self.hooks[event]
            result = self.run_command(["/bin/bash", "-c", command], "{}")

            self.assert_silent_success(result)
        self.assertEqual(self.log_lines(), [])


if __name__ == "__main__":
    unittest.main()
