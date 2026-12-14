import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def committed_codex_hooks():
    config = json.loads((ROOT / "harnesses/codex/hooks.json").read_text())
    for event, groups in config["hooks"].items():
        for group in groups:
            for hook in group["hooks"]:
                yield event, hook


class CodexHooksConfigTests(unittest.TestCase):
    def test_every_hook_has_a_status_message_so_codex_hooks_lists_it_by_name(self):
        unnamed = [
            (event, hook["command"])
            for event, hook in committed_codex_hooks()
            if not hook.get("statusMessage", "").strip()
        ]

        self.assertEqual(unnamed, [])


if __name__ == "__main__":
    unittest.main()
