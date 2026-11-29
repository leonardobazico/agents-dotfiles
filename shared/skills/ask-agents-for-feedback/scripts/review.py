#!/usr/bin/env python3
"""Run one read-only reviewer agent on a review request built from the template."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import agy
import claude
import codex
import copilot
import opencode
from cli_arguments import add_directory_argument

AGENTS = {
    "claude": claude.run_review,
    "agy": agy.run_review,
    "codex": codex.run_review,
    "copilot": copilot.run_review,
    "opencode": opencode.run_review,
}
ARTIFACT_TYPES = ["DOCUMENT", "CODE", "PLAN", "PR", "DESIGN", "OTHER"]
TEMPLATE = (
    Path(__file__).resolve().parents[2]
    / "templates"
    / "request-feedback.template.prompt.md"
)
NO_PATHS = "No specific paths — explore as needed."
NO_FOCUS_AREAS = "No specific focus areas — review holistically."
NO_CONSTRAINTS = "No additional constraints."
PLACEHOLDER = re.compile(
    r"<(ARTIFACT_TYPE|ARTIFACT|RELEVANT_PATHS|FOCUS_AREAS|CONSTRAINTS)>"
)


@dataclass(frozen=True)
class ReviewFields:
    artifact_type: str
    artifact: str
    paths: list[str]
    focus_areas: list[str]
    constraints: list[str]


def format_bullets(items: list[str], default: str) -> str:
    return "\n".join(f"- {item}" for item in items) if items else default


def build_prompt(template: str, fields: ReviewFields) -> str:
    values = {
        "ARTIFACT_TYPE": fields.artifact_type,
        "ARTIFACT": fields.artifact,
        "RELEVANT_PATHS": format_bullets(fields.paths, NO_PATHS),
        "FOCUS_AREAS": format_bullets(fields.focus_areas, NO_FOCUS_AREAS),
        "CONSTRAINTS": format_bullets(fields.constraints, NO_CONSTRAINTS),
    }
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], template)


def parse_non_blank(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("must not be blank")
    return value


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("agent", choices=AGENTS)
    parser.add_argument("--artifact", required=True, type=parse_non_blank)
    parser.add_argument("--type", required=True, choices=ARTIFACT_TYPES)
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--focus", action="append", default=[])
    parser.add_argument("--constraint", action="append", default=[])
    add_directory_argument(parser)
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    options = parse_arguments(arguments)
    fields = ReviewFields(
        options.type, options.artifact, options.path, options.focus, options.constraint
    )
    prompt = build_prompt(TEMPLATE.read_text(encoding="utf-8"), fields)
    return AGENTS[options.agent](prompt, options.add_dir)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
