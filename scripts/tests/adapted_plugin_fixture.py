import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "assemble_adapted_plugin.py"
ADAPTER_SENTENCE = (
    "In Claude Code, read [the Claude Code adapter]"
    "(../../docs/harness/claude-code.md) once per session before you follow this "
    "skill. It maps the Cursor names in pstack skills to Claude Code."
)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def make_claude_code_tree(root: Path, with_adapter_sentence: bool = True) -> Path:
    tree = root / "claude-code"
    write(
        tree / "plugin.json",
        json.dumps({"name": "pstack", "version": "1.2.3", "description": "desc"}),
    )
    write(tree / "README.md", "readme\n")
    write(tree / "LICENSE", "MIT\n")
    write(tree / "agents" / "poteto-agent.md", "agent\n")
    write(tree / "docs" / "harness" / "claude-code.md", "claude adapter\n")
    write(tree / "docs" / "guide" / "01-setup.md", "guide\n")
    first_line = ADAPTER_SENTENCE if with_adapter_sentence else "No adapter here."
    write(
        tree / "skills" / "swarm" / "SKILL.md",
        f"---\nname: swarm\n---\n\n{first_line}\n\n"
        "See [setup](../../docs/guide/01-setup.md).\n",
    )
    write(
        tree / "skills" / "correct" / "SKILL.md",
        "---\nname: correct\ndisable-model-invocation: true\n---\n\nFix it.\n",
    )
    return tree


class AssembleTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp())
        self.adapter = self.work / "adapter.md"
        self.adapter.write_text("# pstack in this agent\n")
        self.out = self.work / "out"

    def assemble(self, harness: str, tree: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "assemble",
                harness,
                str(tree),
                str(self.adapter),
                str(self.out),
            ],
            capture_output=True,
            text=True,
        )

    def skill_text(self, *parts: str) -> str:
        return self.out.joinpath(*parts).read_text()
