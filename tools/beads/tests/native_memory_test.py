import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[3]
NATIVE_MEMORY = REPO / "tools/beads/native_memory.py"
CODEX_TOML = pathlib.Path(".codex/config.toml")
TRUST_HASH = "sha256:" + "ab" * 32
CODEX_FIXTURE = f"""model = "gpt-test"

[projects."/work/example"]
trust_level = "trusted"

[hooks.state]

[hooks.state."plugin:hooks/hooks.json:session_start:0:0"]
trusted_hash = "{TRUST_HASH}"
enabled = true
"""
APPENDED = "\n[features]\nmemories = false\n"


def run_native_memory(command: str, home: pathlib.Path, state: pathlib.Path):
    return subprocess.run(
        [
            sys.executable,
            str(NATIVE_MEMORY),
            command,
            "--home",
            str(home),
            "--state",
            str(state),
        ],
        capture_output=True,
        text=True,
    )


class NativeMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name) / "home"
        self.state = pathlib.Path(tmp.name) / "state" / "beads-native-memory.json"
        self.config = self.home / CODEX_TOML
        self.config.parent.mkdir(parents=True)

    def write_config(self, text: str):
        self.config.write_text(text)

    def record_state(self, prior: str | None, appended: str | None = None):
        entry = {"prior": prior, "appended": appended}
        self.state.parent.mkdir(exist_ok=True)
        recorded = {str(CODEX_TOML): {"features.memories": entry}}
        self.state.write_text(json.dumps(recorded))

    def assert_restores(self, original: str):
        result = run_native_memory("restore", self.home, self.state)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(original, self.config.read_text())
        self.assertFalse(self.state.exists())

    def test_restore_puts_back_prior_value(self):
        before = CODEX_FIXTURE + "\n[features]\n"
        self.write_config(before + "memories = false\nhooks = true\n")
        self.record_state(prior="memories = true")
        self.assert_restores(before + "memories = true\nhooks = true\n")

    def test_restore_puts_back_a_prior_line_with_a_comment(self):
        self.write_config("[features]\nmemories = false\nhooks = true\n")
        self.record_state(prior="memories=true # keep")
        self.assert_restores("[features]\nmemories=true # keep\nhooks = true\n")

    def test_restore_keeps_a_value_the_user_changed_since(self):
        changed = "[features]\nmemories = true\nhooks = true\n"
        for prior in (None, "memories = false # mine"):
            with self.subTest(prior=prior):
                self.write_config(changed)
                self.record_state(prior=prior)
                self.assert_restores(changed)

    def test_restore_removes_the_table_setup_appended(self):
        self.write_config(CODEX_FIXTURE + APPENDED)
        self.record_state(prior=None, appended=APPENDED)
        self.assert_restores(CODEX_FIXTURE)

    def test_restore_keeps_other_keys_in_a_table_it_did_not_create(self):
        self.write_config("[ features ] # flags\nmemories = false\nhooks = true\n")
        self.record_state(prior=None)
        self.assert_restores("[ features ] # flags\nhooks = true\n")

    def test_restore_keeps_a_bare_trailing_features_header(self):
        self.write_config("a = 1\n[features]\nmemories = false")
        self.record_state(prior=None, appended="\nmemories = false")
        self.assert_restores("a = 1\n[features]")

    def test_restore_keeps_a_config_without_a_trailing_newline(self):
        self.write_config('model = "x"\n' + APPENDED)
        self.record_state(prior=None, appended="\n" + APPENDED)
        self.assert_restores('model = "x"')

    def test_unsafe_shapes_are_refused_and_left_untouched(self):
        unsafe_configs = {
            "dotted key": "features.memories = false\n",
            "inline table": "features = { hooks = true }\n",
            "quoted header": '["features"]\nhooks = true\n',
            "repeated header": "[features]\n[features]\n",
            "multiline array": 'allow = [\n  "a",\n  "b",\n]\n[x]\n',
            "multiline string": 'note = """\n[features]\n"""\n',
        }
        for label, original in unsafe_configs.items():
            with self.subTest(label):
                self.write_config(original)
                self.record_state(prior="memories = true")
                recorded = self.state.read_text()
                result = run_native_memory("restore", self.home, self.state)
                self.assertNotEqual(0, result.returncode)
                self.assertIn("cannot safely edit", result.stderr)
                self.assertIn("restore features.memories by hand", result.stderr)
                self.assertEqual(original, self.config.read_text())
                self.assertEqual(recorded, self.state.read_text())

    def test_restore_skips_a_config_that_no_longer_exists(self):
        self.record_state(prior=None)
        result = run_native_memory("restore", self.home, self.state)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertFalse(self.config.exists())

    def test_restore_without_state_does_nothing(self):
        self.write_config(CODEX_FIXTURE)
        result = run_native_memory("restore", self.home, self.state)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(CODEX_FIXTURE, self.config.read_text())

    def test_off_is_no_longer_a_command(self):
        self.write_config(CODEX_FIXTURE)
        result = run_native_memory("off", self.home, self.state)
        self.assertEqual(2, result.returncode)
        self.assertEqual(CODEX_FIXTURE, self.config.read_text())


if __name__ == "__main__":
    unittest.main()
