#!/usr/bin/env python3
"""Grade a skill's eval cases by running each prompt under Codex CLI."""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from codex_evals.cases import read_cases, read_history_revision
from codex_evals.codex_agent import CodexAgent
from codex_evals.grading import Result, RunOptions, Systems, run_cases
from codex_evals.judge import Judge
from codex_evals.processes import GitStatus
from codex_evals.workspaces import EvalWorkspace

ISOLATION_LIMIT = (
    "Older revisions in the clone history and the absolute --repo path"
    " still hold the skill;"
    " check traces for such reads. The without-skill arm also drops"
    " ~/.codex/AGENTS.md, hooks, and memories, so baseline deltas"
    " mix the skill with global instructions."
)


def format_result(result: Result) -> str:
    status = "PASS" if result.passed else "FAIL"
    label = f"{result.case} {result.grader} (run {result.run})"
    if not result.counted:
        return f"INFO {label}: {status}, not counted, {result.notes}"
    if result.passed:
        return f"{status} {label}"
    return f"{status} {label}\n  notes: {result.notes}\n  trace: {result.trace_path}"


def format_score(case: str, counted: list[Result]) -> str:
    case_results = [r for r in counted if r.case == case]
    passed = sum(r.passed for r in case_results)
    return f"SCORE {case} {passed}/{len(case_results)}"


def format_scores(results: list[Result]) -> list[str]:
    counted = [r for r in results if r.counted]
    cases = dict.fromkeys(r.case for r in counted)
    return [format_score(case, counted) for case in cases]


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, epilog=ISOLATION_LIMIT)
    parser.add_argument("evals_dir", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--case", default="*")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--without-skill", action="store_true")
    parser.add_argument("--gate-skill-loaded", action="store_true")
    return parser.parse_args(arguments)


def find_hidden_paths(evals_dir: Path, repo: Path) -> tuple[Path, ...]:
    evaluated = evals_dir.resolve().relative_to(repo.resolve())
    return (evaluated.parent / "SKILL.md", evaluated)


def name_arm(without_skill: bool) -> str:
    return "without-skill" if without_skill else "with-skill"


def build_run_options(options: argparse.Namespace) -> RunOptions:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_name = f"{timestamp}-{name_arm(options.without_skill)}"
    return RunOptions(
        repo=options.repo,
        results_dir=options.evals_dir / "results" / "codex" / run_name,
        runs=options.runs,
        gate_skill_loaded=options.gate_skill_loaded,
        skill_name=options.evals_dir.resolve().parent.name,
        hidden_paths=find_hidden_paths(options.evals_dir, options.repo),
        history_revision=read_history_revision(options.evals_dir),
    )


def create_systems(options: argparse.Namespace) -> Systems:
    return Systems(
        CodexAgent.create(options.model, options.without_skill),
        Judge.create(),
        GitStatus.create(),
        EvalWorkspace.create(),
    )


def main(arguments: list[str], systems: Systems | None = None) -> int:
    options = parse_arguments(arguments)
    systems = systems or create_systems(options)
    cases = read_cases(options.evals_dir, options.case)
    results = run_cases(cases, systems, build_run_options(options))
    print("\n".join([format_result(r) for r in results] + format_scores(results)))
    return 1 if any(r.counted and not r.passed for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
