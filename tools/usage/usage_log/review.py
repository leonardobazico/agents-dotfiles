import calendar
from datetime import date
from typing import TextIO

from usage_log.beads import BeadsCli


def run(today: date, beads: BeadsCli, stdout: TextIO) -> int:
    superseded = beads.open_reviews()
    due = one_month_after(today)
    issue_id = beads.create_review(due)
    for issue in superseded:
        beads.close(issue)
    stdout.write(f"usage-review-next: created {issue_id}, deferred until {due}\n")
    return 0


def one_month_after(day: date) -> date:
    year, month_index = divmod(day.year * 12 + day.month, 12)
    last_day = calendar.monthrange(year, month_index + 1)[1]
    return date(year, month_index + 1, min(day.day, last_day))
