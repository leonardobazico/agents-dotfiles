from usage_test_support import UsageHomeTestCase, read_fixture

SESSION_START = read_fixture("codex", "session_start")
DOLLAR_PROMPT = read_fixture("codex", "user_prompt_dollar")
SKILL_MD_SHELL = read_fixture("codex", "post_tool_use_bash_skill_md")
OTHER_SHELL = read_fixture("codex", "post_tool_use_bash_other")
CODEX_SKILLS = ".codex/plugins/cache/agents-dotfiles-adapted/pstack/0.15.51/skills"


def prompting(prompt: str) -> dict:
    return {**DOLLAR_PROMPT, "prompt": prompt}


def running(command: str, cwd: str = SKILL_MD_SHELL["cwd"]) -> dict:
    return {**SKILL_MD_SHELL, "cwd": cwd, "tool_input": {"command": command}}


class CodexTestCase(UsageHomeTestCase):
    def codex_skill_md(self, skill: str = "correct") -> str:
        return str(self.home / CODEX_SKILLS / skill / "SKILL.md")
