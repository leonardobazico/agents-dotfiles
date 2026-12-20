from pathlib import Path

from usage_test_support import UsageHomeTestCase, make_skill, read_fixture

SESSION_START = read_fixture("opencode", "session_execution_started")
SUBAGENT_SESSION_START = read_fixture("opencode", "session_execution_started_subagent")
SKILL_CALL = read_fixture("opencode", "tool_execute_after_skill")
SUBAGENT_SKILL_CALL = read_fixture("opencode", "tool_execute_after_skill_subagent")
SKILL_MD_READ = read_fixture("opencode", "tool_execute_after_read_skill_md")
RELATIVE_READ = read_fixture("opencode", "tool_execute_after_read_relative")
SUBAGENT_SKILL_MD_READ = read_fixture("opencode", "tool_execute_after_read_subagent")
OPENCODE_SKILLS = ".config/opencode/skills"
PSTACK_LISTING = ".config/opencode/pstack/installed-skills.txt"
PSTACK_SKILLS = ("correct", "poteto-mode")
UNLISTED_SKILL = "control-ui"


def calling_skill(skill_id: str, call: dict = SKILL_CALL) -> dict:
    return {**call, "args": {"id": skill_id}}


def reading(path, read: dict = SKILL_MD_READ) -> dict:
    return {**read, "args": {"path": str(path)}}


class OpenCodeTestCase(UsageHomeTestCase):
    def setUp(self):
        super().setUp()
        for skill in (*PSTACK_SKILLS, UNLISTED_SKILL):
            make_skill(self.home / OPENCODE_SKILLS, skill)
        listing = self.home / PSTACK_LISTING
        listing.parent.mkdir(parents=True)
        listing.write_text("".join(f"{skill}\n" for skill in PSTACK_SKILLS))

    def opencode_skill_md(self, skill: str = "correct") -> Path:
        return self.home / OPENCODE_SKILLS / skill / "SKILL.md"

    def run_opencode(self, payload, **extra_env: str):
        return self.run_agent("opencode", payload, **extra_env)
