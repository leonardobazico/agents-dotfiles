import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
store = importlib.import_module("usage_log.store")

MACHINE = "8d0c8a9e-4f3e-4b7a-9d55-0c1f2a3b4c5d"


def skill(agent: str, session: str, name: str, by: str, when="2026-12-10"):
    return store.Event(when, MACHINE, agent, session, "skill", name, by)


def session(agent: str, token: str, when="2026-12-10"):
    return store.Event(when, MACHINE, agent, token, "session", "", "")


def rule_check(rule_id: str, when="2026-12-10"):
    return store.Event(when, MACHINE, "", "", "rule-check", rule_id, "")
