from dataclasses import dataclass
from pathlib import Path

from codex_evals.cases import Case, Grader
from codex_evals.codex_agent import CodexAgent
from codex_evals.judge import Judge, Verdict
from codex_evals.processes import GitStatus
from codex_evals.traces import Trace, skill_loaded
from codex_evals.workspaces import EvalWorkspace

REPO_UNCHANGED = "repo-unchanged"


@dataclass(frozen=True)
class Result:
    case: str
    grader: str
    run: int
    passed: bool
    notes: str
    trace_path: Path
    counted: bool


@dataclass(frozen=True)
class RunOptions:
    repo: Path
    results_dir: Path
    runs: int
    gate_skill_loaded: bool
    skill_name: str
    hidden_paths: tuple[Path, ...]
    history_revision: str


@dataclass(frozen=True)
class Systems:
    agent: CodexAgent
    judge: Judge
    git_status: GitStatus
    workspace: EvalWorkspace


@dataclass(frozen=True)
class CaseRun:
    case: Case
    run: int
    trace: Trace
    trace_path: Path


def build_result(
    case_run: CaseRun, grader_name: str, verdict: Verdict, counted: bool
) -> Result:
    return Result(
        case_run.case.name,
        grader_name,
        case_run.run,
        verdict.passed,
        verdict.notes,
        case_run.trace_path,
        counted,
    )


def grade_skill_use(case_run: CaseRun, grader: Grader, options: RunOptions) -> Result:
    used = skill_loaded(case_run.trace, options.skill_name)
    notes = "skill file read" if used else "skill file not read"
    verdict = Verdict(used == grader.expect_used, notes)
    return build_result(case_run, grader.name, verdict, options.gate_skill_loaded)


def grade(
    case_run: CaseRun, grader: Grader, systems: Systems, options: RunOptions
) -> Result:
    if grader.kind == "tool_used":
        return grade_skill_use(case_run, grader, options)
    verdict = systems.judge.grade(grader.claim, case_run.case.prompt, case_run.trace)
    return build_result(case_run, grader.name, verdict, True)


def compare_porcelain(before: str, after: str) -> Verdict:
    if before == after:
        return Verdict(True, "")
    return Verdict(False, f"git status changed from {before!r} to {after!r}")


def run_agent_in_workspace(
    case: Case, systems: Systems, options: RunOptions
) -> tuple[Trace, Verdict]:
    hidden = list(options.hidden_paths)
    with systems.workspace.prepare(
        options.repo, hidden, options.history_revision
    ) as workspace:
        before = systems.git_status.porcelain(workspace)
        trace = systems.agent.run(case.prompt, workspace)
        after = systems.git_status.porcelain(workspace)
    return trace, compare_porcelain(before, after)


def run_case_once(
    case: Case, run: int, systems: Systems, options: RunOptions
) -> list[Result]:
    trace, unchanged = run_agent_in_workspace(case, systems, options)
    trace_path = options.results_dir / f"{case.name}-{run}.jsonl"
    trace_path.write_text(trace.events_jsonl, encoding="utf-8")
    case_run = CaseRun(case, run, trace, trace_path)
    results = [grade(case_run, g, systems, options) for g in case.graders]
    return results + [build_result(case_run, REPO_UNCHANGED, unchanged, True)]


def run_cases(cases: list[Case], systems: Systems, options: RunOptions) -> list[Result]:
    options.results_dir.mkdir(parents=True, exist_ok=True)
    runs = range(1, options.runs + 1)
    return [
        r
        for case in cases
        for run in runs
        for r in run_case_once(case, run, systems, options)
    ]
