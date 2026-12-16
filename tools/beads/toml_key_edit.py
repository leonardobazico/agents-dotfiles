from __future__ import annotations

import re


class UnsafeConfigError(Exception):
    pass


def split_dotted(key: str) -> tuple[str, str]:
    table, _, name = key.rpartition(".")
    return table, name


def line_ending(line: str) -> str:
    return line[len(line.rstrip("\r\n")) :]


def is_table_header(line: str, table: str) -> bool:
    return (
        re.match(rf"^\s*\[\s*{re.escape(table)}\s*\]\s*(#.*)?$", line.rstrip("\r\n"))
        is not None
    )


def starts_any_header(line: str) -> bool:
    return line.lstrip().startswith("[")


def has_unbalanced_brackets(line: str) -> bool:
    if starts_any_header(line) or "=" not in line:
        return False
    return line.count("[") != line.count("]") or line.count("{") != line.count("}")


def unsafe_shape(lines: list[str], table: str) -> str | None:
    shapes = {
        "dotted key": rf"^\s*{re.escape(table)}\s*\.",
        "inline table": rf"^\s*{re.escape(table)}\s*=",
        "quoted header": rf"^\s*\[\s*[\"']{re.escape(table)}[\"']",
    }
    for label, pattern in shapes.items():
        if any(re.match(pattern, line) for line in lines):
            return label
    if sum(is_table_header(line, table) for line in lines) > 1:
        return "repeated header"
    if any('"""' in line or "'''" in line for line in lines):
        return "multiline string"
    if any(has_unbalanced_brackets(line) for line in lines):
        return "multiline array or table"
    return None


def table_start(lines: list[str], table: str) -> int | None:
    return next(
        (i for i, line in enumerate(lines) if is_table_header(line, table)), None
    )


def table_end(lines: list[str], start: int) -> int:
    return next(
        (i for i in range(start + 1, len(lines)) if starts_any_header(lines[i])),
        len(lines),
    )


def find_key_line(lines: list[str], start: int, name: str) -> int | None:
    end = table_end(lines, start)
    return next(
        (
            i
            for i in range(start + 1, end)
            if re.match(rf"^\s*{re.escape(name)}\s*=", lines[i])
        ),
        None,
    )


def assigns_false(line: str) -> bool:
    return re.match(r"[^=]*=\s*false\s*(#.*)?$", line) is not None


def checked_lines(text: str, key: str) -> tuple[list[str], str, str]:
    table, name = split_dotted(key)
    lines = text.splitlines(keepends=True)
    shape = unsafe_shape(lines, table)
    if shape:
        raise UnsafeConfigError(shape)
    return lines, table, name


def restore_key(text: str, key: str, entry: dict) -> str:
    appended = entry["appended"]
    if appended and text.endswith(appended):
        return text[: -len(appended)]
    lines, table, name = checked_lines(text, key)
    start = table_start(lines, table)
    index = None if start is None else find_key_line(lines, start, name)
    if index is None or not assigns_false(lines[index]):
        return text
    if entry["prior"] is None:
        del lines[index]
    else:
        lines[index] = entry["prior"] + line_ending(lines[index])
    return "".join(lines)
