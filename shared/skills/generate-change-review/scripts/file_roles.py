from __future__ import annotations

from pathlib import Path

CONFIG_NAMES = {
    "Makefile",
    "Dockerfile",
    "Justfile",
    "AGENTS.md",
    "CLAUDE.md",
    "pyproject.toml",
    "package.json",
    "Cargo.toml",
    "go.mod",
}
CONFIG_EXTS = {".json", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".conf", ".env"}
DOC_EXTS = {".md", ".rst", ".txt", ".adoc"}


def infer_role(path: str) -> str:
    lower = path.lower()
    name = Path(path).name
    suffix = Path(path).suffix.lower()
    if (
        "/tests/" in lower
        or lower.startswith("tests/")
        or "/test/" in lower
        or lower.endswith(("_test.py", "_test.sh", "_test.go", ".test.ts", ".spec.ts"))
        or name.startswith("test_")
    ):
        return "test"
    if lower.startswith("docs/") or name.lower() == "readme.md" or suffix in DOC_EXTS:
        return "config" if name in CONFIG_NAMES else "docs"
    if name in CONFIG_NAMES or suffix in CONFIG_EXTS or lower.startswith(".github/"):
        return "config"
    return "prod"
