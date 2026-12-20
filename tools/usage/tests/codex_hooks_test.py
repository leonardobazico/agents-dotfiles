import json
import unittest

from codex_test_support import (
    CODEX_SKILLS,
    DOLLAR_PROMPT,
    SESSION_START,
    CodexTestCase,
    prompting,
    running,
)
from usage_test_support import (
    REPO,
    REPO_SKILL,
    CommittedHooksTestCase,
    kind_name_invoked_by,
)

HOOK_COMMAND = (
    '[ -x "$HOME/.local/bin/usage-log" ] || exit 0; "$HOME/.local/bin/usage-log" codex'
)


class CodexHookTests(CodexTestCase):
    def test_codex_session_start_logs_session(self):
        result = self.run_codex(SESSION_START)

        self.assert_silent_success(result)
        [line] = self.log_lines()
        self.assertEqual(line.split("\t")[2], "codex")
        self.assertEqual(kind_name_invoked_by(line), ["session", "", ""])
        self.assertNotIn(SESSION_START["session_id"], line)

    def test_codex_dollar_prompt_logs_user_skill(self):
        prompts = [DOLLAR_PROMPT, prompting("please use $pstack:correct here.")]
        for payload in prompts:
            with self.subTest(prompt=payload["prompt"]):
                result = self.run_codex(payload)

                self.assert_silent_success(result)
                self.assertEqual(self.logged()[-1], ["skill", "pstack:correct", "user"])

    def test_codex_bare_dollar_repo_skill_logs_user_skill(self):
        self.run_codex(prompting(f"use ${REPO_SKILL} on this file"))

        self.assertEqual(self.logged(), [["skill", REPO_SKILL, "user"]])

    def test_codex_prompt_ignores_bare_slash_and_unknown_names(self):
        for prompt in (f"/{REPO_SKILL} now", "$correct now", "$help", "cost $5"):
            with self.subTest(prompt=prompt):
                self.run_codex(prompting(prompt))

                self.assertEqual(self.log_lines(), [])


class CommittedCodexHookTests(CommittedHooksTestCase):
    config_path = REPO / "harnesses/codex/hooks.json"

    def test_hooks_call_the_logger_on_new_sessions_prompts_and_shell(self):
        self.assertEqual(
            self.hooks,
            {
                "SessionStart": ("startup|clear", HOOK_COMMAND),
                "UserPromptSubmit": ("", HOOK_COMMAND),
                "PostToolUse": ("Bash", HOOK_COMMAND),
            },
        )

    def test_usage_hook_is_the_last_group_of_its_event(self):
        settings = json.loads(self.config_path.read_text())
        for event in self.hooks:
            last_group = settings["hooks"][event][-1]
            with self.subTest(event=event):
                self.assertEqual(
                    [hook["command"] for hook in last_group["hooks"]], [HOOK_COMMAND]
                )

    def test_committed_hooks_log_through_the_stowed_binary(self):
        read = running(f"sed -n 1,200p {self.home / CODEX_SKILLS}/correct/SKILL.md")

        lines = self.run_committed_hooks(
            [
                ("SessionStart", SESSION_START),
                ("UserPromptSubmit", prompting("then $pstack:correct")),
                ("PostToolUse", read),
                ("PostToolUse", read),
            ]
        )

        self.assertEqual(
            lines,
            [
                ["session", "", ""],
                ["skill", "pstack:correct", "user"],
                ["skill", "pstack:correct", "model"],
            ],
        )

    def test_committed_hooks_exit_zero_without_the_binary(self):
        self.assert_committed_hooks_exit_zero_without_the_binary()


if __name__ == "__main__":
    unittest.main()
