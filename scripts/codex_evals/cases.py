from dataclasses import dataclass
from pathlib import Path

GRADER_KINDS = ("llm", "tool_used")


@dataclass(frozen=True)
class Grader:
    name: str
    kind: str
    claim: str
    expect_used: bool


@dataclass(frozen=True)
class Case:
    name: str
    prompt: str
    graders: list[Grader]


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text.strip()
    header, _, body = text[len("---\n") :].partition("\n---")
    pairs = [line.split(":", 1) for line in header.splitlines() if ":" in line]
    return {key.strip(): value.strip() for key, value in pairs}, body.strip()


def read_grader(path: Path) -> Grader:
    fields, claim = split_frontmatter(path.read_text(encoding="utf-8"))
    kind = fields.get("type", "")
    if kind not in GRADER_KINDS:
        raise ValueError(f"{path}: unsupported grader type {kind!r}")
    return Grader(path.stem, kind, claim, fields.get("max") != "0")


def read_case(case_dir: Path) -> Case:
    _, prompt = split_frontmatter((case_dir / "prompt.md").read_text(encoding="utf-8"))
    grader_paths = sorted((case_dir / "graders").glob("*.md"))
    return Case(case_dir.name, prompt, [read_grader(p) for p in grader_paths])


def read_cases(evals_dir: Path, pattern: str) -> list[Case]:
    case_dirs = sorted(
        p for p in evals_dir.glob(pattern) if (p / "prompt.md").is_file()
    )
    return [read_case(p) for p in case_dirs]


def read_history_revision(evals_dir: Path) -> str:
    path = evals_dir / "history-revision"
    try:
        revision = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError as error:
        raise ValueError(f"{path}: history revision file is missing") from error
    if not revision:
        raise ValueError(f"{path}: history revision file is empty")
    return revision
