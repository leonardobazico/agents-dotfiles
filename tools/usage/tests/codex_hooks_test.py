import json
import unittest

from usage_test_support import (
    REPO,
    REPO_SKILL,
    CommittedHooksTestCase,
    UsageHomeTestCase,
    kind_name_invoked_by,
    read_fixture,
)

SESSION_START = read_fixture("codex", "session_start")
DOLLAR_PROMPT = read_fixture("codex", "user_prompt_dollar")
SKILL_MD_SHELL = read_fixture("codex", "post_tool_use_bash_skill_md")
OTHER_SHELL = read_fixture("codex", "post_tool_use_bash_other")
CODEX_SKILLS = ".codex/plugins/cache/agents-dotfiles-adapted/pstack/0.15.51/skills"
SUPERPOWERS_SKILLS = (
    ".codex/plugins/cache/openai-curated-remote/superpowers/7.1.0/skills"
)
HOOK_COMMAND = (
    '[ -x "$HOME/.local/bin/usage-log" ] || exit 0; "$HOME/.local/bin/usage-log" codex'
)


def prompting(prompt: str) -> dict:
    return {**DOLLAR_PROMPT, "prompt": prompt}


def running(command: str, cwd: str = SKILL_MD_SHELL["cwd"]) -> dict:
    return {**SKILL_MD_SHELL, "cwd": cwd, "tool_input": {"command": command}}


class CodexHookTests(UsageHomeTestCase):
    def codex_skill_md(self, skill: str = "correct") -> str:
        return str(self.home / CODEX_SKILLS / skill / "SKILL.md")

    def logged(self) -> list[list[str]]:
        return [kind_name_invoked_by(line) for line in self.log_lines()]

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

    def test_codex_shell_read_of_skill_md_logs_model(self):
        captured = SKILL_MD_SHELL["tool_input"]["command"]
        command = captured.replace("/home/user", str(self.home))

        result = self.run_codex(running(command))

        self.assert_silent_success(result)
        self.assertEqual(self.logged(), [["skill", "pstack:correct", "model"]])

    def test_codex_shell_read_forms_resolve_each_skill_md(self):
        stowed = self.home / ".agents/skills"
        stowed.mkdir(parents=True)
        (stowed / REPO_SKILL).symlink_to(self.repo / "shared/skills" / REPO_SKILL)
        superpowers = f"$HOME/{SUPERPOWERS_SKILLS}/brainstorming/SKILL.md"
        command = (
            f'cat "{superpowers}" && rtk read ~/.agents/skills/{REPO_SKILL}/SKILL.md'
            f"; sed -n 1,80p {CODEX_SKILLS}/correct/SKILL.md"
        )

        self.run_codex(running(command, cwd=str(self.home)))

        names = [name for _, name, _ in self.logged()]
        self.assertEqual(
            names, ["superpowers:brainstorming", REPO_SKILL, "pstack:correct"]
        )

    def test_codex_shell_command_without_skill_md_is_dropped(self):
        payloads = [
            OTHER_SHELL,
            running(f"cat {self.home / CODEX_SKILLS}/correct/README.md"),
            running(f"cat /work/client/.agents/skills/{REPO_SKILL}/SKILL.md"),
            running(f"ls {self.home / CODEX_SKILLS}/*/SKILL.md"),
            {**SKILL_MD_SHELL, "tool_input": self.codex_skill_md()},
        ]
        for payload in payloads:
            with self.subTest(payload=payload["tool_input"]):
                result = self.run_codex(payload)

                self.assert_silent_success(result)
                self.assertEqual(self.log_lines(), [])

    def test_codex_prompt_then_read_same_turn_counts_once(self):
        self.run_codex(DOLLAR_PROMPT)
        self.run_codex(running(f"sed -n 1,200p {self.codex_skill_md()}"))

        self.assertEqual(self.logged(), [["skill", "pstack:correct", "user"]])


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
