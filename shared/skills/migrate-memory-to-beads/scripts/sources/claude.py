import re
from pathlib import Path

from inventory import MemoryEntry

INDEX_NAME = "MEMORY.md"
NON_ALPHANUMERIC = re.compile(r"[^A-Za-z0-9]")


def encode_directory_name(name: str) -> str:
    return NON_ALPHANUMERIC.sub("-", name)


def parse_memory_file(content: str) -> tuple[dict[str, str], str]:
    lines = content.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, content
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            metadata = _parse_frontmatter(lines[1:end])
            if metadata is None:
                return {}, content
            return metadata, "".join(lines[end + 1 :])
    return {}, content


def _parse_frontmatter(lines: list[str]) -> dict[str, str] | None:
    metadata: dict[str, str] = {}
    in_nested_block = False
    for line in lines:
        key, separator, value = line.strip().partition(":")
        if not separator or not key:
            return None
        value = value.strip().strip('"')
        is_nested = line.startswith(" ")
        if not is_nested:
            in_nested_block = key == "metadata" and not value
        if not value and not is_nested:
            continue
        if is_nested and not in_nested_block:
            return None
        metadata[key] = value
    return metadata


def _build_entry(memory_file: Path) -> MemoryEntry:
    metadata, text = parse_memory_file(memory_file.read_text())
    return MemoryEntry(
        id=memory_file.name, source_path=memory_file, metadata=metadata, text=text
    )


def discover(home: Path, repo: Path) -> list[MemoryEntry]:
    project = home / ".claude" / "projects" / encode_directory_name(str(repo))
    memory_files = sorted((project / "memory").glob("*.md"))
    return [_build_entry(file) for file in memory_files if file.name != INDEX_NAME]


def _is_index_line_for(line: str, file_name: str) -> bool:
    pattern = rf"^\s*- \[[^\]]*\]\((\./)?{re.escape(file_name)}\)"
    return re.match(pattern, line) is not None


def remove_source(entry: MemoryEntry) -> None:
    index = entry.source_path.with_name(INDEX_NAME)
    entry.source_path.unlink()
    if not index.is_file():
        return
    lines = index.read_text().splitlines(keepends=True)
    kept = [x for x in lines if not _is_index_line_for(x, entry.source_path.name)]
    index.write_text("".join(kept))
