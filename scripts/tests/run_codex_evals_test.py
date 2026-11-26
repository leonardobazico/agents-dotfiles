import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from codex_evals_support import (
    SKILL_NAME,
    cases,
    codex_agent,
    grading,
    judge,
    processes,
    recorded_trace,
    runner,
    trace_reading_skill_file,
    workspaces,
)

SKILL_USE_GRADER = "---\ntype: tool_used\ntool: Skill\nmin: 0\nmax: 0\n---\n"


def llm_grader(name):
    return cases.Grader(name, "llm", f"claim {name}", True)


def skill_expectation_case():
    grader = cases.Grader("00-skill-used", "tool_used", "", False)
    return cases.Case("no-trigger", "Write a commit message.", [grader])


def null_systems(traces, verdicts=(), porcelain=("", "")):
    return grading.Systems(
        agent=codex_agent.CodexAgent.create_null(list(traces)),
        judge=judge.Judge.create_null(list(verdicts)),
        git_status=processes.GitStatus.create_null(list(porcelain)),
        workspace=workspaces.EvalWorkspace.create_null(),
    )


class RunCodexEvalsTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        self.evals_dir = self.root / SKILL_NAME / "evals"
        self.write(self.evals_dir / "history-revision", "abc1234\n")

    def write(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def run_options(self, runs=1, gate_skill_loaded=False):
        return grading.RunOptions(
            repo=self.root,
            results_dir=self.root / "results",
            runs=runs,
            gate_skill_loaded=gate_skill_loaded,
            skill_name=SKILL_NAME,
            hidden_paths=(),
            history_revision="abc1234",
        )

    def run_main(self, systems, flags=()):
        arguments = [str(self.evals_dir), "--model", "m", "--repo", str(self.root)]
        arguments += list(flags)
        with contextlib.redirect_stdout(io.StringIO()):
            return runner.main(arguments, systems)

    def test_run_cases_grades_each_grader_per_run(self):
        case = cases.Case(
            "solo", "Summarize f15df47.", [llm_grader("01-a"), llm_grader("02-b")]
        )
        verdicts = [
            judge.Verdict(True, ""),
            judge.Verdict(False, "invents a co-author"),
        ]
        systems = null_systems([recorded_trace()], verdicts)

        results = grading.run_cases([case], systems, self.run_options())

        self.assertEqual([r.passed for r in results], [True, False, True])
        self.assertEqual(results[2].grader, "repo-unchanged")
        self.assertEqual(results[1].notes, "invents a co-author")
        self.assertEqual(
            {g["request"] for g in systems.judge.track_grades()}, {case.prompt}
        )
        self.assertEqual(systems.agent.track_runs()[0]["prompt"], case.prompt)
        self.assertEqual(
            [g["claim"] for g in systems.judge.track_grades()],
            ["claim 01-a", "claim 02-b"],
        )

    def test_run_cases_fails_when_skill_expectation_not_met(self):
        systems = null_systems([trace_reading_skill_file()])
        options = self.run_options(gate_skill_loaded=True)

        results = grading.run_cases([skill_expectation_case()], systems, options)

        self.assertFalse(results[0].passed)
        self.assertTrue(results[0].counted)

    def test_skill_loaded_result_is_informational_without_gate(self):
        self.write(self.evals_dir / "no-trigger/prompt.md", "Write a commit message.\n")
        self.write(self.evals_dir / "no-trigger/graders/00-a.md", SKILL_USE_GRADER)
        systems = null_systems([trace_reading_skill_file()])

        results = grading.run_cases(
            [skill_expectation_case()], systems, self.run_options()
        )
        exit_code = self.run_main(null_systems([trace_reading_skill_file()]))

        self.assertFalse(results[0].passed)
        self.assertFalse(results[0].counted)
        self.assertEqual(exit_code, 0)

    def test_run_cases_fails_when_repo_changes(self):
        case = cases.Case("solo", "Summarize it.", [])
        systems = null_systems([recorded_trace()], porcelain=["", " M SKILL.md"])

        results = grading.run_cases([case], systems, self.run_options())

        self.assertEqual(results[-1].grader, "repo-unchanged")
        self.assertFalse(results[-1].passed)
        self.assertIn("SKILL.md", results[-1].notes)

    def test_run_cases_saves_trace_per_run(self):
        trace = recorded_trace()
        case = cases.Case("solo", "Summarize it.", [llm_grader("01-a")])
        systems = null_systems([trace], [judge.Verdict(False, "wrong")])

        results = grading.run_cases([case], systems, self.run_options(runs=2))

        for run in (1, 2):
            path = self.root / "results" / f"solo-{run}.jsonl"
            self.assertEqual(path.read_text(), trace.events_jsonl)
        failing = [r for r in results if not r.passed]
        self.assertEqual(
            [r.trace_path for r in failing],
            [self.root / "results/solo-1.jsonl", self.root / "results/solo-2.jsonl"],
        )

    def test_run_cases_runs_agent_in_a_workspace_without_the_skill(self):
        self.write(self.evals_dir / "solo/prompt.md", "Summarize it.\n")
        systems = null_systems([recorded_trace()])

        self.run_main(systems)

        preparation = systems.workspace.track_preparations()[0]
        agent_repo = Path(systems.agent.track_runs()[0]["repo"])
        self.assertEqual(preparation["source"], self.root)
        self.assertEqual(preparation["revision"], "abc1234")
        self.assertEqual(agent_repo, preparation["workspace"])
        self.assertNotEqual(agent_repo, self.root)
        self.assertEqual(
            preparation["hidden"],
            [Path(SKILL_NAME, "SKILL.md"), Path(SKILL_NAME, "evals")],
        )

    def test_repo_unchanged_reads_status_of_the_workspace(self):
        case = cases.Case("solo", "Summarize it.", [])
        systems = null_systems([recorded_trace()])

        grading.run_cases([case], systems, self.run_options())

        workspace = systems.workspace.track_preparations()[0]["workspace"]
        self.assertEqual(systems.git_status.track_reads(), [workspace, workspace])

    def test_main_separates_results_by_arm(self):
        self.write(self.evals_dir / "solo/prompt.md", "Summarize it.\n")

        self.run_main(null_systems([recorded_trace()]))
        self.run_main(null_systems([recorded_trace()]), ["--without-skill"])

        results_dirs = sorted(
            d.name for d in (self.evals_dir / "results/codex").iterdir()
        )
        self.assertEqual(len(results_dirs), 2)
        self.assertTrue(results_dirs[0].endswith("-with-skill"), results_dirs)
        self.assertTrue(results_dirs[1].endswith("-without-skill"), results_dirs)

    def test_main_exits_1_when_a_grader_fails(self):
        self.write(self.evals_dir / "solo/prompt.md", "Summarize it.\n")
        self.write(
            self.evals_dir / "solo/graders/01-a.md", "---\ntype: llm\n---\n\nClaim.\n"
        )
        systems = null_systems([recorded_trace()], [judge.Verdict(False, "wrong")])

        exit_code = self.run_main(systems)

        self.assertEqual(exit_code, 1)
        saved_traces = (self.evals_dir / "results/codex").glob("*/solo-1.jsonl")
        self.assertTrue(any(saved_traces))


if __name__ == "__main__":
    unittest.main()
