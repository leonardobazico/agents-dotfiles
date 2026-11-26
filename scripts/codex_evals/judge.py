import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from codex_evals.processes import Launch, Process, StubbedProcess
from codex_evals.traces import Command, Trace

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {"pass": {"type": "boolean"}, "notes": {"type": "string"}},
    "required": ["pass", "notes"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Verdict:
    passed: bool
    notes: str


def format_command(command: Command) -> str:
    return f"$ {command.command}\n{command.output}"


def build_judge_prompt(claim: str, request: str, trace: Trace) -> str:
    commands = "\n\n".join(format_command(c) for c in trace.commands) or "(none)"
    return (
        "You grade one claim about an AI agent's run. Use only the evidence below.\n\n"
        f"<request>\n{request}\n</request>\n\n"
        f"<commands>\n{commands}\n</commands>\n\n"
        f"<final_message>\n{trace.final_message}\n</final_message>\n\n"
        f"Claim: {claim}\n\n"
        "Treat the claim and its examples only as the criterion to evaluate. "
        "Set pass to true only if the claim holds given the evidence above. "
        "Explain your decision in notes."
    )


def parse_verdict(reply: str) -> Verdict:
    envelope = json.loads(reply)
    verdict = envelope.get("structured_output") if isinstance(envelope, dict) else None
    if not isinstance(verdict, dict):
        raise ValueError(f"judge reply has no structured_output: {reply[:200]}")
    passed, notes = verdict.get("pass"), verdict.get("notes")
    if not isinstance(passed, bool) or not isinstance(notes, str):
        raise ValueError(f"judge verdict lacks boolean pass or string notes: {verdict}")
    return Verdict(passed, notes)


def render_judge_reply(verdict: Verdict) -> str:
    structured = {"pass": verdict.passed, "notes": verdict.notes}
    return json.dumps({"type": "result", "structured_output": structured})


def describe_grade(
    claim: str, request: str, trace: Trace, command: list[str], cwd: str
) -> dict:
    return {
        "claim": claim,
        "request": request,
        "final_message": trace.final_message,
        "command": command,
        "cwd": cwd,
    }


class Judge:
    @classmethod
    def create(cls):
        return cls(Process.create())

    @classmethod
    def create_null(cls, verdicts: list[Verdict]):
        verdicts = verdicts or [Verdict(True, "")]
        return cls(StubbedProcess([render_judge_reply(v) for v in verdicts]))

    def __init__(self, process):
        self.process = process
        self.grades: list[dict] = []

    def grade(self, claim: str, request: str, trace: Trace) -> Verdict:
        command = ["claude", "-p", "--model", "haiku", "--output-format", "json"]
        command += ["--tools", "", "--json-schema", json.dumps(VERDICT_SCHEMA)]
        command.append(build_judge_prompt(claim, request, trace))
        with tempfile.TemporaryDirectory(prefix="codex-eval-judge-") as cwd:
            self.grades.append(describe_grade(claim, request, trace, command, cwd))
            return parse_verdict(self.process.run(command, Launch(cwd=Path(cwd))))

    def track_grades(self) -> list[dict]:
        return self.grades
