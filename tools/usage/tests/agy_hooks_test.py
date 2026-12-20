import json
import unittest
from pathlib import Path

from agy_test_support import (
    FIXTURES,
    LATER_INVOCATION,
    SESSION_ID_KEYS,
    SESSION_START,
    SKILL_MD_READ,
    SUBAGENT_CALL,
    SUBAGENT_SESSION_START,
    SUBAGENT_SKILL_MD_READ,
    WOKEN_BY_SUBAGENT,
    AgyTestCase,
    prompting,
    reading,
)
from usage_test_support import REPO_SKILL, USAGE_OFF_VARIABLE

AGY_README = ".gemini/config/plugins/pstack/README.md"
SYSTEM_PYTHON = Path("/usr/bin/python3")


class AgyHookTests(AgyTestCase):
    def test_agy_always_prints_empty_json(self):
        payloads = [*FIXTURES, "", "not json", "[]", '{"hookEventName": 7}']
        for payload in payloads:
            with self.subTest(payload=str(payload)[:40]):
                self.assert_empty_reply(self.run_agy(payload))

    def test_agy_prints_empty_json_when_logging_is_off(self):
        result = self.run_agy(SESSION_START, **{USAGE_OFF_VARIABLE: "1"})

        self.assert_empty_reply(result)
        self.assertEqual(self.log_lines(), [])

    def test_agy_session_start_logs_session(self):
        self.run_agy(SESSION_START)

        [line] = self.log_lines()
        self.assertEqual(line.split("\t")[2], "agy")
        self.assertEqual(self.logged(), [["session", "", ""]])
        self.assertNotIn(SESSION_START["conversationId"], line)

    def test_agy_subagent_session_start_is_not_a_session(self):
        self.run_agy(SUBAGENT_SESSION_START)

        self.assertEqual(self.log_lines(), [])

    def test_agy_pre_invocation_first_call_logs_bare_slash(self):
        self.run_agy(prompting("please run /correct now"))

        self.assertEqual(self.logged(), [["skill", "pstack:correct", "user"]])

    def test_agy_prompt_resolves_repo_and_prefixed_skills(self):
        prompt = f"/{REPO_SKILL} then /superpowers:brainstorming"

        self.run_agy(prompting(prompt))

        names = [name for _, name, _ in self.logged()]
        self.assertEqual(names, [REPO_SKILL, "superpowers:brainstorming"])

    def test_agy_slash_inside_path_is_ignored(self):
        for prompt in ("see src/correct/notes", "/hidden now", "/help", "/templates"):
            with self.subTest(prompt=prompt):
                self.run_agy(prompting(prompt))

                self.assertEqual(self.log_lines(), [])

    def test_agy_later_invocations_are_ignored(self):
        self.run_agy(prompting("please run /correct now", LATER_INVOCATION))

        self.assertEqual(self.log_lines(), [])

    def test_agy_read_file_of_skill_md_logs_model(self):
        self.run_agy(reading(self.agy_skill_md()))

        self.assertEqual(self.logged(), [["skill", "pstack:correct", "model"]])

    def test_agy_read_file_in_subagent_logs_subagent(self):
        skill_md = self.agy_skill_md("superpowers", "brainstorming")

        self.run_agy(reading(skill_md, SUBAGENT_SKILL_MD_READ))

        self.assertEqual(
            self.logged(), [["skill", "superpowers:brainstorming", "subagent"]]
        )

    def test_agy_subagent_load_shares_the_parent_session_token(self):
        parent = {
            **SESSION_START,
            "conversationId": "parent",
            "rootConversationId": "parent",
        }
        child = {
            **reading(self.agy_skill_md()),
            "conversationId": "child",
            "rootConversationId": "parent",
        }

        self.run_agy(parent)
        self.run_agy(child)

        session_line, skill_line = self.log_lines()
        self.assertEqual(session_line.split("\t")[3], skill_line.split("\t")[3])

    def test_agy_read_of_repo_skill_through_stowed_link_logs_bare_name(self):
        stowed = self.home / ".gemini/config/skills"
        stowed.mkdir(parents=True)
        (stowed / REPO_SKILL).symlink_to(self.repo / "shared/skills" / REPO_SKILL)

        self.run_agy(reading(stowed / REPO_SKILL / "SKILL.md"))

        self.assertEqual(self.logged(), [["skill", REPO_SKILL, "model"]])

    def test_agy_other_reads_and_tools_are_dropped(self):
        payloads = [
            SUBAGENT_CALL,
            SKILL_MD_READ,
            reading(self.agy_skill_md("other-plugin", "hidden")),
            reading(self.home / AGY_README),
        ]
        for payload in payloads:
            with self.subTest(payload=payload["toolCall"]):
                self.assert_empty_reply(self.run_agy(payload))
                self.assertEqual(self.log_lines(), [])

    def test_agy_turn_woken_by_a_subagent_does_not_count_the_prompt_again(self):
        prompt = f"/{REPO_SKILL} with a subagent"
        woken = {**WOKEN_BY_SUBAGENT, "lastUserInput": prompt}
        first_turn = {**woken, "initialNumSteps": 1}
        read = reading(self.repo / "shared/skills" / REPO_SKILL / "SKILL.md")
        read = {**read, **{key: woken[key] for key in SESSION_ID_KEYS}}

        for payload in (first_turn, read, woken, read):
            self.run_agy(payload)

        self.assertEqual(
            self.logged(),
            [["skill", REPO_SKILL, "user"], ["skill", REPO_SKILL, "model"]],
        )
        state_text = "".join(
            path.read_text() for path in self.state_home.rglob("*") if path.is_file()
        )
        self.assertNotIn(prompt, state_text)

    def test_agy_new_prompt_after_a_repeat_counts_again(self):
        for prompt in (
            "/correct now",
            "/correct now",
            "something else",
            "/correct now",
        ):
            self.run_agy(prompting(prompt))

        self.assertEqual(
            self.logged(),
            [["skill", "pstack:correct", "user"], ["skill", "pstack:correct", "user"]],
        )

    def test_agy_prompt_then_read_same_turn_counts_once(self):
        self.run_agy(prompting("please run /correct now"))
        self.run_agy(reading(self.agy_skill_md()))

        self.assertEqual(self.logged(), [["skill", "pstack:correct", "user"]])

    @unittest.skipUnless(SYSTEM_PYTHON.exists(), "no /usr/bin/python3")
    def test_agy_logs_under_the_system_python_the_desktop_app_finds(self):
        command = [str(SYSTEM_PYTHON), str(self.usage_log), "agy"]
        payload = json.dumps(reading(self.agy_skill_md()))

        result = self.run_command(command, payload)

        self.assert_empty_reply(result)
        self.assertEqual(self.logged(), [["skill", "pstack:correct", "model"]])


if __name__ == "__main__":
    unittest.main()
