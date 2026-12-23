from __future__ import annotations

import re
import shlex
from collections.abc import Iterator
from itertools import takewhile
from pathlib import PurePath

SHELLS = {"bash", "sh", "zsh"}
LAUNCHERS = {
    "!",
    "{",
    "bypass",
    "command",
    "do",
    "elif",
    "else",
    "env",
    "exec",
    "if",
    "nohup",
    "proxy",
    "rtk",
    "sudo",
    "then",
    "time",
    "timeout",
    "until",
    "while",
    "xargs",
}
BD_FLAGS_WITH_VALUE = {
    "-C",
    "--directory",
    "--db",
    "--database",
    "--actor",
    "--dolt-auto-commit",
    "--mem-profile",
}
LAUNCHER_FLAGS_WITH_VALUE = {"-C", "-s", "-u"}
LAUNCHER_ARGUMENT = re.compile(r"-.*|\w+=.*|\d+\w?", re.DOTALL)
SEPARATORS = ";&|()<>`\n"
HEREDOC = re.compile(
    r"<<-?[ \t]*[\\'\"]?(?P<tag>[\w-]+)['\"]?"
    r"(?P<rest>[^\n]*\n)(?P<body>.*?)^[ \t]*(?P=tag)[ \t]*$",
    re.DOTALL | re.MULTILINE,
)
SHELL = r"(?:\S*/)?(?:bash|sh|zsh)"
SHELL_BEFORE_HEREDOC = re.compile(rf"(?:^|[\s;&|(]){SHELL}(?:\s+-\S*)*\s*$")
SHELL_AFTER_HEREDOC = re.compile(rf"\|\s*{SHELL}\b")
QUOTED_OR_COMMENT = re.compile(
    r"""("(?:\\.|[^"\\])*"|'[^']*')|(?:(?<=\s)|^)#[^\n]*""", re.MULTILINE
)


def drop_heredoc_text(command: str) -> str:
    def replace(match: re.Match) -> str:
        line = command[: match.start()].rpartition("\n")[2]
        is_script = SHELL_BEFORE_HEREDOC.search(line) or SHELL_AFTER_HEREDOC.search(
            match["rest"]
        )
        return match["rest"] + (match["body"] if is_script else "")

    return HEREDOC.sub(replace, command)


def drop_comments(text: str) -> str:
    return QUOTED_OR_COMMENT.sub(lambda match: match[1] or "", text)


def read_tokens(text: str) -> Iterator[str]:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        yield from lexer
    except ValueError:
        return


def split_commands(text: str) -> Iterator[list[str]]:
    words: list[str] = []
    for token in read_tokens(text):
        if token and set(token) <= set(SEPARATORS):
            yield words
            words = []
            continue
        words.append(token)
    yield words


def program_name(word: str) -> str:
    return PurePath(word).name


def drop_launchers(words: list[str]) -> list[str]:
    remaining = iter(words)
    for word in remaining:
        if word in LAUNCHER_FLAGS_WITH_VALUE:
            next(remaining, None)
        elif not LAUNCHER_ARGUMENT.fullmatch(word) and (
            program_name(word) not in LAUNCHERS
        ):
            return [word, *remaining]
    return []


def subcommands(arguments: list[str]) -> list[str]:
    names = []
    remaining = iter(arguments)
    for argument in remaining:
        if argument in BD_FLAGS_WITH_VALUE:
            next(remaining, None)
        elif not argument.startswith("-"):
            names.append(argument)
    return names


def inline_script(arguments: list[str]) -> str:
    remaining = iter(arguments)
    for flag in takewhile(lambda word: word.startswith("-"), remaining):
        if re.fullmatch(r"-\w*c\w*", flag):
            return next(remaining, "")
        if re.fullmatch(r"-\w*[oO]", flag):
            next(remaining, None)
    return ""


def is_push(arguments: list[str]) -> bool:
    if {"-h", "--help"} & set(arguments):
        return False
    names = subcommands(arguments)
    return names[:1] == ["sync"] or names[:2] in (
        ["dolt", "push"],
        ["federation", "sync"],
    )


def contains_direct_push(command: str) -> bool:
    text = drop_comments(drop_heredoc_text(command).replace("\\\n", " "))
    for words in map(drop_launchers, split_commands(text)):
        if not words:
            continue
        program, arguments = program_name(words[0]), words[1:]
        if program == "bd" and is_push(arguments):
            return True
        if program in SHELLS and contains_direct_push(inline_script(arguments)):
            return True
    return False
