import json
import shutil
import subprocess
import time
import unittest

from opencode_test_support import OPENCODE_SKILLS, OpenCodeTestCase
from usage_test_support import FIXTURES, USAGE_PACKAGE

PLUGIN = USAGE_PACKAGE / "opencode/plugins/usage-log.js"
DRIVER = FIXTURES.parent / "opencode_plugin_driver.mjs"
PLUGIN_EVENTS = json.loads((FIXTURES / "opencode/plugin_events.json").read_text())
CAPTURED_SKILLS = "/Users/example/config/opencode/skills"
NODE = shutil.which("node")
CHILD_WAIT_SECONDS = 10


def failed(step: dict) -> dict:
    return {"toolExecuted": {**step["toolExecuted"], "status": "error"}}


@unittest.skipUnless(NODE, "node is not installed")
class OpenCodePluginTests(OpenCodeTestCase):
    def setUp(self):
        super().setUp()
        self.plugin_module = self.home.parent / "usage-log.mjs"
        shutil.copyfile(PLUGIN, self.plugin_module)

    def run_plugin(self, steps: list[dict]):
        result = self.run_command(
            [NODE, str(DRIVER), str(self.plugin_module), str(self.home)],
            json.dumps(steps),
        )
        self.wait_for_detached_loggers()
        return result

    def wait_for_detached_loggers(self):
        deadline = time.monotonic() + CHILD_WAIT_SECONDS
        test_root = str(self.home.parent)
        while time.monotonic() < deadline:
            search = subprocess.run(["pgrep", "-f", test_root], capture_output=True)
            if search.returncode != 0:
                return
            time.sleep(0.05)
        self.fail("usage-log processes still running")

    def captured_session(self) -> list[dict]:
        local_skills = str(self.home / OPENCODE_SKILLS)
        return json.loads(
            json.dumps(PLUGIN_EVENTS).replace(CAPTURED_SKILLS, local_skills)
        )

    def stow_usage_log(self):
        (self.home / ".local/bin").mkdir(parents=True)
        (self.home / ".local/bin/usage-log").symlink_to(self.usage_log)

    def test_plugin_parses(self):
        result = subprocess.run(
            [NODE, "--check", str(self.plugin_module)], capture_output=True, text=True
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_plugin_logs_a_captured_session_through_the_stowed_binary(self):
        self.stow_usage_log()

        self.assert_silent_success(self.run_plugin(self.captured_session()))

        self.assertEqual(
            sorted(self.logged()),
            [
                ["session", "", ""],
                ["skill", "pstack:correct", "model"],
                ["skill", "pstack:correct", "model"],
                ["skill", "pstack:correct", "model"],
                ["skill", "pstack:correct", "subagent"],
            ],
        )
        self.assertEqual(len({line.split("\t")[3] for line in self.log_lines()}), 1)

    def test_plugin_counts_a_session_once_across_turns(self):
        self.stow_usage_log()
        [session_start] = PLUGIN_EVENTS[:1]

        self.run_plugin([session_start, session_start])

        self.assertEqual(self.logged(), [["session", "", ""]])

    def test_plugin_skips_failed_tool_calls(self):
        self.stow_usage_log()
        skill_call = PLUGIN_EVENTS[1]

        self.assert_silent_success(self.run_plugin([failed(skill_call)]))

        self.assertEqual(self.log_lines(), [])

    def test_plugin_does_nothing_without_the_binary(self):
        self.assert_silent_success(self.run_plugin(PLUGIN_EVENTS))

        self.assertEqual(self.log_lines(), [])


if __name__ == "__main__":
    unittest.main()
