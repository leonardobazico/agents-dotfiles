import importlib
import io
import json
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

from beads_test_support import RealBeadsTestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
beads = importlib.import_module("usage_log.beads")
review = importlib.import_module("usage_log.review")

TITLE = "Monthly skill and rule review"
CREATE = ["bd", "create", "--type=task", "--labels", "usage-review", "--title"]


def local_date(timestamp: str) -> date:
    utc = timestamp.replace("Z", "+00:00")
    return datetime.fromisoformat(utc).astimezone().date()


def run_review(cli, today: date) -> str:
    stdout = io.StringIO()
    exit_code = review.run(today, cli, stdout)
    assert exit_code == 0
    return stdout.getvalue()


class NullReviewTests(unittest.TestCase):
    def test_first_run_creates_one_deferred_review(self):
        cli = beads.BeadsCli.create_null()

        run_review(cli, date(2026, 12, 20))

        [create, defer] = cli.track_commands()
        self.assertEqual(create[: len(CREATE) + 1], [*CREATE, f"{TITLE} 2027-01"])
        self.assertEqual(defer, ["bd", "defer", "null-1", "--until", "2027-01-20"])

    def test_next_closes_open_review_and_creates_the_next(self):
        cli = beads.BeadsCli.create_null(open_reviews=["usage-1", "usage-2"])

        run_review(cli, date(2027, 1, 20))

        commands = cli.track_commands()
        self.assertEqual(commands[0][: len(CREATE) + 1], [*CREATE, f"{TITLE} 2027-02"])
        self.assertEqual(
            commands[1:],
            [
                ["bd", "defer", "null-1", "--until", "2027-02-20"],
                ["bd", "close", "usage-1"],
                ["bd", "close", "usage-2"],
            ],
        )

    def test_due_date_is_one_calendar_month_later(self):
        cli = beads.BeadsCli.create_null()

        output = run_review(cli, date(2026, 1, 31))

        self.assertEqual(cli.track_commands()[-1][-1], "2026-02-28")
        self.assertIn("deferred until 2026-02-28", output)

    def test_december_rolls_into_january(self):
        self.assertEqual(review.one_month_after(date(2026, 12, 31)), date(2027, 1, 31))


class RealReviewTests(RealBeadsTestCase):
    def setUp(self):
        super().setUp()
        self.cli = beads.BeadsCli.create(self.repo)

    def reviews(self, *status: str) -> list[dict]:
        listed = self.bd("list", "--label", "usage-review", "--all", "--json")
        return [issue for issue in json.loads(listed) if issue["status"] in status]

    def test_first_run_creates_one_deferred_review(self):
        run_review(self.cli, date(2026, 12, 20))

        [issue] = self.reviews("deferred")
        self.assertEqual(issue["title"], f"{TITLE} 2027-01")
        self.assertEqual(issue["issue_type"], "task")
        self.assertEqual(local_date(issue["defer_until"]), date(2027, 1, 20))
        self.assertIn("make usage-summary", issue["description"])
        self.assertIn("make usage-review-next", issue["description"])
        self.assertEqual(self.cli.open_reviews(), [issue["id"]])

    def test_next_closes_open_review_and_creates_the_next(self):
        run_review(self.cli, date(2026, 12, 20))
        [first] = self.reviews("deferred")

        run_review(self.cli, date(2027, 1, 20))

        [closed] = self.reviews("closed")
        [current] = self.reviews("deferred")
        self.assertEqual(closed["id"], first["id"])
        self.assertEqual(current["title"], f"{TITLE} 2027-02")
        self.assertEqual(self.cli.open_reviews(), [current["id"]])


if __name__ == "__main__":
    unittest.main()
