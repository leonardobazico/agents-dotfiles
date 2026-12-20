from usage_test_support import UsageHomeTestCase, kind_name_invoked_by, read_fixture

SESSION_START = read_fixture("agy", "session_start")
SUBAGENT_SESSION_START = read_fixture("agy", "session_start_subagent")
FIRST_INVOCATION = read_fixture("agy", "pre_invocation_first")
LATER_INVOCATION = read_fixture("agy", "pre_invocation_later")
SKILL_MD_READ = read_fixture("agy", "post_tool_use_read_file_skill_md")
SUBAGENT_SKILL_MD_READ = read_fixture("agy", "post_tool_use_read_file_subagent")
SUBAGENT_CALL = read_fixture("agy", "post_tool_use_invoke_subagent")
WOKEN_BY_SUBAGENT = read_fixture("agy", "pre_invocation_after_subagent")
FIXTURES = [
    SESSION_START,
    SUBAGENT_SESSION_START,
    FIRST_INVOCATION,
    LATER_INVOCATION,
    SKILL_MD_READ,
    SUBAGENT_SKILL_MD_READ,
    SUBAGENT_CALL,
    WOKEN_BY_SUBAGENT,
]
AGY_PLUGINS = ".gemini/config/plugins"
EMPTY_REPLY = "{}\n"


SESSION_ID_KEYS = ("conversationId", "rootConversationId")
SESSION_IDS = {key: SKILL_MD_READ[key] for key in SESSION_ID_KEYS}


def prompting(prompt: str, invocation: dict = FIRST_INVOCATION) -> dict:
    return {**invocation, **SESSION_IDS, "lastUserInput": prompt}


def reading(path, read: dict = SKILL_MD_READ) -> dict:
    return {**read, "toolCall": {**read["toolCall"], "args": {"Path": str(path)}}}


class AgyTestCase(UsageHomeTestCase):
    def agy_skill_md(self, plugin: str = "pstack", skill: str = "correct") -> str:
        return str(self.home / AGY_PLUGINS / plugin / "skills" / skill / "SKILL.md")

    def logged(self) -> list[list[str]]:
        return [kind_name_invoked_by(line) for line in self.log_lines()]

    def assert_empty_reply(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, EMPTY_REPLY)
        self.assertEqual(result.stderr, "")
