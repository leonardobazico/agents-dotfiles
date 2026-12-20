import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

TABLE = Path(__file__).resolve().parents[1] / "agents-md-rules.tsv"
COLUMNS = ["id", "quote", "enforcer", "reports-firing"]
REPORTS_FIRING = {"yes": True, "no": False}
BULLET = re.compile(r"^(- |\d+\. )")
FENCE = "```"
BULLET_PREVIEW_LENGTH = 60


@dataclass(frozen=True)
class Rule:
    id: str
    quote: str
    enforcer: str
    reports_firing: bool


def load(path: Path) -> list[Rule]:
    header, *rows = path.read_text().splitlines()
    if header.split("\t") != COLUMNS:
        raise ValueError(f"{path}: header must be {COLUMNS}")
    return [parse_row(row) for row in rows]


def parse_row(row: str) -> Rule:
    rule_id, quote, enforcer, reports_firing = row.split("\t")
    if reports_firing not in REPORTS_FIRING:
        raise ValueError(f"{rule_id}: reports-firing must be yes or no")
    return Rule(rule_id, quote, enforcer, REPORTS_FIRING[reports_firing])


def bullets(agents_md: str) -> list[str]:
    found: list[str] = []
    inside_bullet = False
    for line in unfenced_lines(agents_md):
        continues = inside_bullet and line.startswith(" ") and bool(line.strip())
        if continues:
            found[-1] += " " + line.strip()
        starts = bool(BULLET.match(line))
        if starts:
            found.append(line)
        inside_bullet = continues or starts
    return found


def unfenced_lines(markdown: str) -> Iterator[str]:
    inside_fence = False
    for line in markdown.splitlines():
        is_fence = line.lstrip().startswith(FENCE)
        inside_fence ^= is_fence
        yield "" if inside_fence or is_fence else line


def problems(rules: list[Rule], agents_md: str) -> list[str]:
    found = bullets(agents_md)
    return [*quote_problems(rules, found), *bullet_problems(rules, found)]


def quote_problems(rules: list[Rule], found: list[str]) -> list[str]:
    return [
        f"row {rule.id}: quote matches {matches} bullets, expected 1: {rule.quote!r}"
        for rule in rules
        if (matches := sum(rule.quote in bullet for bullet in found)) != 1
    ]


def bullet_problems(rules: list[Rule], found: list[str]) -> list[str]:
    return [
        f"bullet has no row: {bullet[:BULLET_PREVIEW_LENGTH]!r}"
        for bullet in found
        if not any(rule.quote in bullet for rule in rules)
    ]
