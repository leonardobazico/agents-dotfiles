import json
import tempfile
import unittest
from pathlib import Path

from codex_evals_support import (
    FIXTURES,
    SKILL_NAME,
    cases,
    judge,
    recorded_trace,
    trace_naming_missing_skill_file,
    trace_reading_skill_file,
    traces,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class CodexEvalsParsingTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.case_dir = Path(temporary_directory.name) / "case"

    def write(self, relative_path, content):
        path = self.case_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_read_case_strips_frontmatter_and_orders_graders(self):
        self.write("prompt.md", "---\ntags: [x]\n---\n\nSummarize it.\n")
        self.write("graders/02-b.md", "---\ntype: llm\n---\n\nClaim B.\n")
        self.write(
            "graders/01-a.md",
            "---\ntype: tool_used\ntool: Skill\nmin: 0\nmax: 0\n---\n",
        )

        case = cases.read_case(self.case_dir)

        self.assertEqual(case.name, "case")
        self.assertEqual(case.prompt, "Summarize it.")
        self.assertEqual([g.name for g in case.graders], ["01-a", "02-b"])
        self.assertEqual(case.graders[0].kind, "tool_used")
        self.assertFalse(case.graders[0].expect_used)
        self.assertEqual(case.graders[1].claim, "Claim B.")

    def test_read_case_rejects_unknown_grader_type(self):
        self.write("prompt.md", "Summarize it.\n")
        self.write("graders/01-a.md", "---\ntype: regex\n---\n\nClaim.\n")

        with self.assertRaises(ValueError):
            cases.read_case(self.case_dir)

    def test_read_history_revision_strips_the_file(self):
        self.write("history-revision", "  abc1234\n")

        self.assertEqual(cases.read_history_revision(self.case_dir), "abc1234")

    def test_read_history_revision_rejects_missing_and_blank_files(self):
        revision_file = str(self.case_dir / "history-revision")

        with self.assertRaises(ValueError) as missing:
            cases.read_history_revision(self.case_dir)
        self.assertIn(revision_file, str(missing.exception))

        self.write("history-revision", " \n")
        with self.assertRaises(ValueError) as blank:
            cases.read_history_revision(self.case_dir)
        self.assertIn(revision_file, str(blank.exception))

    def test_parse_trace_reads_recorded_codex_events(self):
        subject = "keep rtk opencode init from editing CLAUDE.md"

        trace = recorded_trace()

        self.assertEqual(len(trace.commands), 1)
        self.assertIn("git log", trace.commands[0].command)
        self.assertIn(subject, trace.commands[0].output)
        self.assertIn(subject, trace.final_message)

    def test_build_judge_prompt_delimits_request_commands_and_final_message(self):
        trace = traces.Trace(
            [traces.Command("git log -1", "first output")], "the final summary", ""
        )

        prompt = judge.build_judge_prompt("the claim text", "the user request", trace)

        for tag, content in [
            ("request", "the user request"),
            ("commands", "first output"),
            ("final_message", "the final summary"),
        ]:
            self.assertIn(f"<{tag}>\n", prompt)
            self.assertLess(prompt.index(f"<{tag}>"), prompt.index(content))
            self.assertLess(prompt.index(content), prompt.index(f"</{tag}>"))
        self.assertGreater(
            prompt.index("the claim text"), prompt.index("</final_message>")
        )
        self.assertIn("given the evidence above", prompt)
        self.assertNotIn("for the final message", prompt)

    def test_judge_runs_without_tools_outside_the_repo(self):
        grader = judge.Judge.create_null([judge.Verdict(True, "")])

        grader.grade("the claim text", "the user request", recorded_trace())

        graded = grader.track_grades()[0]
        tools_flag = graded["command"].index("--tools")
        self.assertEqual(graded["command"][tools_flag + 1], "")
        self.assertFalse(Path(graded["cwd"]).is_relative_to(REPO_ROOT))
        self.assertNotEqual(Path(graded["cwd"]), Path.cwd())

    def test_parse_verdict_reads_recorded_claude_reply(self):
        reply = (FIXTURES / "claude_judge_reply.json").read_text()
        notes = json.loads(reply)["structured_output"]["notes"]

        verdict = judge.parse_verdict(reply)

        self.assertEqual(verdict, judge.Verdict(True, notes))

    def test_parse_verdict_rejects_non_json_and_missing_keys(self):
        missing_notes = json.dumps({"structured_output": {"pass": True}})
        wrong_type = json.dumps({"structured_output": {"pass": "yes", "notes": ""}})

        for reply in ["PASS", missing_notes, wrong_type, "[]"]:
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                judge.parse_verdict(reply)

    def test_skill_loaded_detects_skill_file_read(self):
        self.assertTrue(traces.skill_loaded(trace_reading_skill_file(), SKILL_NAME))
        self.assertFalse(traces.skill_loaded(recorded_trace(), SKILL_NAME))

    def test_skill_loaded_ignores_command_that_printed_no_skill_content(self):
        trace = trace_naming_missing_skill_file()

        self.assertFalse(traces.skill_loaded(trace, SKILL_NAME))


if __name__ == "__main__":
    unittest.main()
