import importlib
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SKILL_NAME = "summarize-collaborative-changes"

sys.path.insert(0, str(SCRIPTS))
cases = importlib.import_module("codex_evals.cases")
codex_agent = importlib.import_module("codex_evals.codex_agent")
grading = importlib.import_module("codex_evals.grading")
judge = importlib.import_module("codex_evals.judge")
processes = importlib.import_module("codex_evals.processes")
workspaces = importlib.import_module("codex_evals.workspaces")
traces = importlib.import_module("codex_evals.traces")
runner = importlib.import_module("run_codex_evals")


def command_event(command, output):
    item = {
        "id": "item_1",
        "type": "command_execution",
        "command": command,
        "aggregated_output": output,
        "exit_code": 0,
        "status": "completed",
    }
    return json.dumps({"type": "item.completed", "item": item}) + "\n"


def trace_reading_skill_file():
    return traces.parse_trace(
        command_event(
            f"cat ~/.agents/skills/{SKILL_NAME}/SKILL.md", f"---\nname: {SKILL_NAME}\n"
        )
    )


def trace_naming_missing_skill_file():
    return traces.parse_trace(
        command_event(f"sed -n '1,260p' shared/skills/{SKILL_NAME}/SKILL.md", "")
    )


def recorded_trace():
    return traces.parse_trace((FIXTURES / "codex_exec_events.jsonl").read_text())
