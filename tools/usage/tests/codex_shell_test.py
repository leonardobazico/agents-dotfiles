import unittest

from codex_test_support import (
    CODEX_SKILLS,
    DOLLAR_PROMPT,
    OTHER_SHELL,
    SKILL_MD_SHELL,
    CodexTestCase,
    running,
)
from usage_test_support import REPO_SKILL

SUPERPOWERS_SKILLS = (
    ".codex/plugins/cache/openai-curated-remote/superpowers/7.1.0/skills"
)


class CodexShellTests(CodexTestCase):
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

    def test_codex_commands_that_print_a_skill_md_log_model(self):
        skill_md = self.codex_skill_md()
        commands = [
            f"head -n 40 {skill_md}",
            f"tail -5 {skill_md}",
            f"nl -ba {skill_md}",
            f"awk 'NR<20' {skill_md}",
            f"bat --plain {skill_md}",
            f"less {skill_md}",
            f"/bin/cat {skill_md}",
            f"rtk read {skill_md} --head-lines 5",
            f"ls {self.home / CODEX_SKILLS} && cat {skill_md} | head",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.run_codex(running(command))

                self.assertEqual(
                    self.logged()[-1], ["skill", "pstack:correct", "model"]
                )

    def test_codex_commands_that_search_a_skill_md_are_dropped(self):
        skill_md = self.codex_skill_md()
        commands = [
            f"grep -n name {skill_md}",
            f"ls -la {skill_md}",
            f"find {skill_md} -newer /tmp",
            f"rg description {skill_md}",
            f"rtk grep name {skill_md}",
            f"grep -l name {skill_md} | head -1",
            f"cat notes.txt; wc -l {skill_md}",
        ]
        for command in commands:
            with self.subTest(command=command):
                result = self.run_codex(running(command))

                self.assert_silent_success(result)
                self.assertEqual(self.log_lines(), [])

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


if __name__ == "__main__":
    unittest.main()
