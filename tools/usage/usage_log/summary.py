from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import TextIO

from usage_log import store
from usage_log.beads import BeadsCli
from usage_log.report import Tracked, Window, render, title

LAST_SUMMARY_FILE = "last-summary"
CONFIRMATIONS = {"y", "yes"}
CONFIRMATION_PROMPT = "Write this summary to beads and run make beads-push? [y/N] "


@dataclass(frozen=True)
class Terminal:
    stdin: TextIO
    stdout: TextIO

    def show(self, text: str) -> None:
        self.stdout.write(text)
        self.stdout.flush()

    def confirm(self, prompt: str) -> bool:
        self.show(prompt)
        return self.stdin.readline().strip().lower() in CONFIRMATIONS


def first_unsummarized_day(state: Path, today: date) -> date:
    last_summary = state / LAST_SUMMARY_FILE
    if last_summary.exists():
        return date.fromisoformat(last_summary.read_text().strip()) + timedelta(days=1)
    dates = [event.date for event in store.read_events(state)]
    return date.fromisoformat(min(dates)) if dates else today


def window(state: Path, today: date) -> Window:
    return Window(first_unsummarized_day(state, today), today - timedelta(days=1))


def run(
    state: Path, today: date, beads: BeadsCli, terminal: Terminal, tracked: Tracked
) -> int:
    summarized = window(state, today)
    if summarized.start > summarized.end:
        terminal.show("usage-summary: nothing to summarize before today\n")
        return 0
    label = machine_label(state, beads)
    body = render(store.read_events(state), summarized, label, tracked)
    terminal.show(f"{body}\n")
    if not terminal.confirm(CONFIRMATION_PROMPT):
        terminal.show("usage-summary: nothing written\n")
        return 0
    beads.record_summary(title(label, summarized), body)
    forget_summarized_days(state, summarized.end)
    beads.push()
    terminal.show(
        f"usage-summary: recorded and pushed; log trimmed through {summarized.end}\n"
    )
    return 0


def show_current(
    state: Path, today: date, beads: BeadsCli, terminal: Terminal, tracked: Tracked
) -> int:
    if not (state / store.MACHINE_ID_FILE).exists():
        terminal.show("usage-current: nothing logged yet on this machine\n")
        return 0
    current = Window(first_unsummarized_day(state, today), today)
    label = machine_label(state, beads)
    terminal.show(render(store.read_events(state), current, label, tracked))
    return 0


def machine_label(state: Path, beads: BeadsCli) -> str:
    return beads.label_for((state / store.MACHINE_ID_FILE).read_text().strip())


def forget_summarized_days(state: Path, end: date) -> None:
    store.keep_events_after(state, str(end))
    store.forget_sessions_last_seen_by(state, str(end))
    store.replace_private_file(state / LAST_SUMMARY_FILE, f"{end}\n")
