import unittest

from claude_test_support import (
    MID_SENTENCE_PROMPT,
    PSTACK_SKILLS,
    SKILL_CALL,
    SLASH_PROMPT,
    SUBAGENT_SKILL_CALL,
    calling_skill,
    kind_name_invoked_by,
    prompting,
    reading,
)
from usage_test_support import REPO_SKILL, UsageHomeTestCase


class ClaudePromptTests(UsageHomeTestCase):
    def test_slash_prompt_logs_user_skill(self):
        result = self.run_claude(SLASH_PROMPT)

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(
            kind_name_invoked_by(line), ["skill", "pstack:correct", "user"]
        )

    def test_mid_sentence_prompt_logs_user_skill(self):
        result = self.run_claude(MID_SENTENCE_PROMPT)

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(kind_name_invoked_by(line), ["skill", "pstack:swarm", "user"])

    def test_bare_repo_skill_slash_prompt_logs_user_skill(self):
        result = self.run_claude(prompting(f"/{REPO_SKILL} on this file"))

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(kind_name_invoked_by(line), ["skill", REPO_SKILL, "user"])

    def test_prompt_matches_only_allowlisted_standalone_names(self):
        prompts = [
            "see /pstack:missing and /client-secret",
            "open /home/user/pstack:correct/notes",
            "run /correct now",
            "read docs/pstack:correct",
            "/help me",
            "ls /usr/bin",
            f"cat /tmp/{REPO_SKILL}/notes",
            f"${REPO_SKILL} is not a Claude Code command",
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                self.run_claude(prompting(prompt))

                self.assertEqual(self.log_lines(), [])

    def test_prompt_logs_each_named_skill_once(self):
        self.run_claude(
            prompting("$superpowers:brainstorming then /pstack:swarm, /pstack:swarm")
        )

        names = [kind_name_invoked_by(line)[1] for line in self.log_lines()]
        self.assertEqual(names, ["superpowers:brainstorming", "pstack:swarm"])

    def test_prompt_then_skill_tool_same_turn_counts_once(self):
        self.run_claude(SLASH_PROMPT)
        self.run_claude(SKILL_CALL)

        [line] = self.log_lines()
        self.assertEqual(
            kind_name_invoked_by(line), ["skill", "pstack:correct", "user"]
        )

    def test_chained_skill_after_prompt_counts_separately(self):
        self.run_claude(prompting("/pstack:poteto-mode do the thing"))
        self.run_claude(calling_skill("pstack:swarm"))

        lines = [kind_name_invoked_by(line) for line in self.log_lines()]
        self.assertEqual(
            lines,
            [
                ["skill", "pstack:poteto-mode", "user"],
                ["skill", "pstack:swarm", "model"],
            ],
        )

    def test_second_load_after_prompt_counts_again(self):
        self.run_claude(SLASH_PROMPT)
        self.run_claude(SKILL_CALL)
        self.run_claude(SKILL_CALL)

        invoked_by = [kind_name_invoked_by(line)[2] for line in self.log_lines()]
        self.assertEqual(invoked_by, ["user", "model"])

    def test_new_prompt_replaces_pending_skills(self):
        self.run_claude(SLASH_PROMPT)
        self.run_claude(prompting("thanks, now something else"))
        self.run_claude(SKILL_CALL)

        invoked_by = [kind_name_invoked_by(line)[2] for line in self.log_lines()]
        self.assertEqual(invoked_by, ["user", "model"])

    def test_prompt_in_another_session_does_not_hide_skill_load(self):
        self.run_claude(SLASH_PROMPT)
        self.run_claude({**SKILL_CALL, "session_id": "another-session"})

        invoked_by = [kind_name_invoked_by(line)[2] for line in self.log_lines()]
        self.assertEqual(invoked_by, ["user", "model"])

    def test_subagent_skill_load_after_prompt_counts_separately(self):
        self.run_claude(SLASH_PROMPT)
        self.run_claude(SUBAGENT_SKILL_CALL)

        invoked_by = [kind_name_invoked_by(line)[2] for line in self.log_lines()]
        self.assertEqual(invoked_by, ["user", "subagent"])

    def test_pending_state_hides_the_session_id(self):
        self.run_claude(SLASH_PROMPT)

        pending = (self.state_home / "agents-dotfiles/pending-prompt.json").read_text()
        self.assertNotIn(SLASH_PROMPT["session_id"], pending)
        self.assertNotIn("fix this", pending)

    def test_read_after_prompt_counts_once(self):
        self.run_claude(SLASH_PROMPT)
        self.run_claude(reading(self.home / PSTACK_SKILLS / "correct/SKILL.md"))

        [line] = self.log_lines()
        self.assertEqual(
            kind_name_invoked_by(line), ["skill", "pstack:correct", "user"]
        )


if __name__ == "__main__":
    unittest.main()
