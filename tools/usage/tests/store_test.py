import importlib
import os
import stat
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
store = importlib.import_module("usage_log.store")


def mode_of(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def sample_event(**overrides):
    fields = {
        "date": "2026-12-20",
        "machine": "8d0c8a9e-4f3e-4b7a-9d55-0c1f2a3b4c5d",
        "agent": "claude",
        "session": "0123456789abcdef",
        "kind": "skill",
        "name": "pstack:correct",
        "invoked_by": "model",
    }
    return store.Event(**{**fields, **overrides})


class StoreTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.state = Path(temporary_directory.name) / "state" / "agents-dotfiles"

    def test_state_dir_prefers_xdg_state_home_over_home(self):
        with_xdg = {"HOME": "/home/user", "XDG_STATE_HOME": "/xdg/state"}
        without_xdg = {"HOME": "/home/user"}

        self.assertEqual(store.state_dir(with_xdg), Path("/xdg/state/agents-dotfiles"))
        self.assertEqual(
            store.state_dir(without_xdg),
            Path("/home/user/.local/state/agents-dotfiles"),
        )

    def test_machine_id_is_created_once_and_reused(self):
        first = store.machine_id(self.state)
        second = store.machine_id(self.state)

        self.assertEqual(first, second)
        self.assertEqual(str(uuid.UUID(first)), first)
        self.assertEqual(mode_of(self.state / "machine-id"), 0o600)

    def test_append_writes_seven_tab_separated_fields(self):
        event = sample_event(kind="session", name="", invoked_by="")

        store.append(self.state, event)

        line = (self.state / "usage.tsv").read_text()
        self.assertEqual(
            line,
            "2026-12-20\t8d0c8a9e-4f3e-4b7a-9d55-0c1f2a3b4c5d\tclaude"
            "\t0123456789abcdef\tsession\t\t\n",
        )
        self.assertEqual(store.read_events(self.state), [event])

    def test_append_keeps_events_with_empty_agent_and_session(self):
        events = [
            sample_event(),
            sample_event(agent="", session="", kind="rule-check", name="r1"),
        ]

        for event in events:
            store.append(self.state, event)

        self.assertEqual(store.read_events(self.state), events)

    def test_session_token_is_stable_per_session_and_not_the_session_id(self):
        session_id = "3f2b8c1e-6a4d-4f7b-9c2e-1d5a7b8e9f01"
        other_id = "c7e1d2a3-0b4f-4e6d-8a9b-2f3e4d5c6b7a"

        first = store.session_token(self.state, "claude", session_id)
        again = store.session_token(self.state, "claude", session_id)
        other = store.session_token(self.state, "claude", other_id)

        self.assertEqual(first, again)
        self.assertNotEqual(first, other)
        self.assertRegex(first, r"^[0-9a-f]{16}$")
        for token in (first, other):
            self.assertNotIn(token, (session_id, other_id))
            self.assertNotIn(token, session_id + other_id)
        tokens_file = (self.state / "session-tokens.json").read_text()
        self.assertNotIn(session_id, tokens_file)

    def test_session_token_differs_per_agent_for_the_same_session_id(self):
        claude = store.session_token(self.state, "claude", "shared-id")
        codex = store.session_token(self.state, "codex", "shared-id")

        self.assertNotEqual(claude, codex)

    def test_session_token_is_empty_without_a_session_id(self):
        self.assertEqual(store.session_token(self.state, "claude", ""), "")

    def test_pending_skill_is_consumed_once(self):
        pending = store.Pending(self.state)
        pending.remember("session", ["pstack:correct"])

        self.assertTrue(pending.consume("session", "pstack:correct"))
        self.assertFalse(pending.consume("session", "pstack:correct"))

    def test_pending_keeps_only_the_most_recent_sessions(self):
        pending = store.Pending(self.state)
        sessions = [
            f"session-{index}" for index in range(store.RECENT_SESSION_LIMIT + 1)
        ]
        for session in sessions:
            pending.remember(session, ["pstack:correct"])

        self.assertFalse(pending.consume(sessions[0], "pstack:correct"))
        self.assertTrue(pending.consume(sessions[1], "pstack:correct"))
        self.assertTrue(pending.consume(sessions[-1], "pstack:correct"))

    def test_corrupt_session_tokens_file_is_treated_as_empty(self):
        self.state.mkdir(parents=True)
        tokens_path = self.state / "session-tokens.json"
        tokens_path.write_text('{"truncated": ')

        token = store.session_token(self.state, "claude", "some-session")

        self.assertRegex(token, r"^[0-9a-f]{16}$")
        self.assertEqual(
            store.session_token(self.state, "claude", "some-session"), token
        )

    def test_corrupt_pending_prompt_file_is_treated_as_empty(self):
        self.state.mkdir(parents=True)
        (self.state / "pending-prompt.json").write_bytes(b"\xff\xfe not json")
        pending = store.Pending(self.state)

        self.assertFalse(pending.consume("session", "pstack:correct"))
        pending.remember("session", ["pstack:correct"])
        self.assertTrue(pending.consume("session", "pstack:correct"))

    def test_state_modes_hold_under_permissive_umask(self):
        previous_umask = os.umask(0o000)
        self.addCleanup(os.umask, previous_umask)

        store.machine_id(self.state)
        store.session_token(self.state, "claude", "some-session")
        store.append(self.state, sample_event())

        self.assertEqual(mode_of(self.state), 0o700)
        for name in ("machine-id", "session-tokens.json", "usage.tsv"):
            with self.subTest(name=name):
                self.assertEqual(mode_of(self.state / name), 0o600)

    def test_append_tightens_permissive_existing_state(self):
        self.state.mkdir(parents=True, mode=0o755)
        os.chmod(self.state, 0o755)
        log = self.state / "usage.tsv"
        log.write_text("")
        os.chmod(log, 0o644)

        store.append(self.state, sample_event())

        self.assertEqual(mode_of(self.state), 0o700)
        self.assertEqual(mode_of(log), 0o600)


if __name__ == "__main__":
    unittest.main()
