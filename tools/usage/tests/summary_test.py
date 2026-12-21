import importlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from summary_test_support import MACHINE, session, skill
from usage_test_support import UsageHomeTestCase, read_fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
beads = importlib.import_module("usage_log.beads")
store = importlib.import_module("usage_log.store")
report = importlib.import_module("usage_log.report")
summary = importlib.import_module("usage_log.summary")

TODAY = date(2026, 12, 20)


class WindowTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.state = Path(temporary_directory.name) / "agents-dotfiles"

    def test_window_starts_at_the_first_event_without_a_last_summary(self):
        store.append(self.state, session("claude", "s1", when="2026-12-05"))
        store.append(self.state, session("claude", "s2", when="2026-12-07"))

        self.assertEqual(
            summary.window(self.state, TODAY), (date(2026, 12, 5), date(2026, 12, 19))
        )

    def test_window_starts_the_day_after_the_last_summary(self):
        store.append(self.state, session("claude", "s1", when="2026-12-05"))
        (self.state / "last-summary").write_text("2026-12-09\n")

        self.assertEqual(
            summary.window(self.state, TODAY), (date(2026, 12, 10), date(2026, 12, 19))
        )

    def test_window_is_empty_without_events(self):
        start, end = summary.window(self.state, TODAY)

        self.assertGreater(start, end)


class LoggedEventsTestCase(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.state = Path(temporary_directory.name) / "agents-dotfiles"
        self.beads = beads.BeadsCli.create_null({MACHINE: "a"})
        store.make_private_dir(self.state)
        (self.state / "machine-id").write_text(f"{MACHINE}\n")
        self.events = [
            session("claude", "s1", when="2026-12-18"),
            skill("claude", "s1", "pstack:correct", "model", when="2026-12-18"),
            session("claude", "s2", when="2026-12-20"),
        ]
        for logged in self.events:
            store.append(self.state, logged)

    def assert_nothing_written(self, log_before: str) -> None:
        self.assertEqual(self.beads.track_commands(), [])
        self.assertEqual((self.state / "usage.tsv").read_text(), log_before)
        self.assertFalse((self.state / "last-summary").exists())


class SummaryRunTests(LoggedEventsTestCase):
    def run_summary(self, answer: str) -> str:
        stdout = io.StringIO()
        terminal = summary.Terminal(io.StringIO(answer), stdout)
        tracked = report.Tracked(("claude",), [])
        exit_code = summary.run(self.state, TODAY, self.beads, terminal, tracked)
        self.assertEqual(exit_code, 0)
        return stdout.getvalue()

    def write_session_tokens(self, last_seen_by_key: dict[str, str]) -> None:
        tokens = {
            key: {"token": f"token-{key}", "last_seen": last_seen}
            for key, last_seen in last_seen_by_key.items()
        }
        (self.state / "session-tokens.json").write_text(json.dumps(tokens))

    def test_declined_confirmation_writes_nothing(self):
        log_before = (self.state / "usage.tsv").read_text()

        output = self.run_summary("n\n")

        self.assertIn("| claude | pstack:correct | model | 1 | 1 |", output)
        self.assert_nothing_written(log_before)

    def test_confirmed_summary_records_pushes_and_trims(self):
        self.run_summary("yes\n")

        [create, push] = self.beads.track_commands()
        self.assertEqual(create[:2], ["bd", "create"])
        self.assertIn("Usage summary a 2026-12-18 to 2026-12-19", create)
        self.assertEqual(push, ["make", "beads-push"])
        self.assertEqual(store.read_events(self.state), [self.events[-1]])
        self.assertEqual((self.state / "last-summary").read_text(), "2026-12-19\n")

    def test_confirmed_summary_prunes_session_tokens_for_summarized_days(self):
        self.write_session_tokens(
            {"old": "2026-12-18", "edge": "2026-12-19", "live": "2026-12-20"}
        )

        self.run_summary("y\n")

        tokens = json.loads((self.state / "session-tokens.json").read_text())
        self.assertEqual(list(tokens), ["live"])

    def test_empty_window_writes_nothing(self):
        (self.state / "last-summary").write_text("2026-12-19\n")

        output = self.run_summary("y\n")

        self.assertIn("nothing to summarize", output)
        self.assertEqual(self.beads.track_commands(), [])


class CurrentUsageTests(LoggedEventsTestCase):
    def show_current(self) -> str:
        stdout = io.StringIO()
        tracked = report.Tracked(("claude",), [])
        exit_code = summary.show_current(
            self.state,
            TODAY,
            self.beads,
            summary.Terminal(io.StringIO(), stdout),
            tracked,
        )
        self.assertEqual(exit_code, 0)
        return stdout.getvalue()

    def test_current_usage_includes_today_and_writes_nothing(self):
        log_before = (self.state / "usage.tsv").read_text()

        output = self.show_current()

        self.assertIn("Usage summary a 2026-12-18 to 2026-12-20", output)
        self.assertIn("| claude | 2 |", output)
        self.assert_nothing_written(log_before)

    def test_current_usage_starts_after_the_last_summary(self):
        (self.state / "last-summary").write_text("2026-12-19\n")

        output = self.show_current()

        self.assertIn("Usage summary a 2026-12-20 to 2026-12-20", output)
        self.assertIn("| claude | 1 |", output)


class SummaryCommandTests(UsageHomeTestCase):
    def test_current_command_shows_a_session_logged_today_without_asking(self):
        self.assert_silent_success(
            self.run_claude(read_fixture("claude", "session_start"))
        )

        result = self.run_command([str(self.usage_log), "current"], "")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"to {date.today()}", result.stdout)
        self.assertIn("| claude | 1 |", result.stdout)
        self.assertNotIn("[y/N]", result.stdout)

    def test_current_command_reports_a_machine_with_nothing_logged(self):
        result = self.run_command([str(self.usage_log), "current"], "")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nothing logged yet", result.stdout)

    def test_summary_command_reports_an_empty_log(self):
        result = self.run_command([str(self.usage_log), "summary"], "")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nothing to summarize", result.stdout)


if __name__ == "__main__":
    unittest.main()
