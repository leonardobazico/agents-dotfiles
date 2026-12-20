import json
import subprocess
import unittest

from agy_test_support import (
    SESSION_START,
    AgyTestCase,
    prompting,
    reading,
)
from usage_test_support import USAGE_PACKAGE

PLUGIN = USAGE_PACKAGE / "antigravity-plugin"
HOOK_COMMAND = (
    "[ -x \"$HOME/.local/bin/usage-log\" ] || { echo '{}'; exit 0; }; "
    '"$HOME/.local/bin/usage-log" agy'
)
HANDLER = {"type": "command", "command": HOOK_COMMAND}


def committed_hooks() -> dict:
    return json.loads((PLUGIN / "hooks.json").read_text())


class AgyPluginTests(AgyTestCase):
    def run_plugin_hook(self, event: str, payload: dict):
        handlers = committed_hooks()["usage"][event]
        if event == "PostToolUse":
            [group] = handlers
            handlers = group["hooks"]
        [handler] = handlers
        return subprocess.run(
            ["/bin/sh", "-c", handler["command"]],
            input=json.dumps(payload),
            cwd=PLUGIN,
            env=self.environment(),
            capture_output=True,
            text=True,
        )

    def stow_usage_log(self):
        (self.home / ".local/bin").mkdir(parents=True)
        (self.home / ".local/bin/usage-log").symlink_to(self.usage_log)

    def test_manifest_names_the_plugin(self):
        manifest = json.loads((PLUGIN / "plugin.json").read_text())

        self.assertEqual(manifest["name"], "agents-dotfiles-usage")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(manifest["description"])

    def test_hooks_call_the_logger_on_sessions_prompts_and_file_reads(self):
        self.assertEqual(
            committed_hooks(),
            {
                "usage": {
                    "SessionStart": [HANDLER],
                    "PreInvocation": [HANDLER],
                    "PostToolUse": [{"matcher": "read_file", "hooks": [HANDLER]}],
                }
            },
        )

    def test_committed_hooks_log_through_the_stowed_binary(self):
        self.stow_usage_log()
        read = reading(self.agy_skill_md())
        steps = [
            ("SessionStart", SESSION_START),
            ("PreInvocation", prompting("then /correct")),
            ("PostToolUse", read),
            ("PostToolUse", read),
        ]

        for event, payload in steps:
            self.assert_empty_reply(self.run_plugin_hook(event, payload))

        self.assertEqual(
            self.logged(),
            [
                ["session", "", ""],
                ["skill", "pstack:correct", "user"],
                ["skill", "pstack:correct", "model"],
            ],
        )

    def test_committed_hooks_print_empty_json_without_the_binary(self):
        for event in ("SessionStart", "PreInvocation", "PostToolUse"):
            with self.subTest(event=event):
                self.assert_empty_reply(self.run_plugin_hook(event, SESSION_START))
        self.assertEqual(self.log_lines(), [])


if __name__ == "__main__":
    unittest.main()
