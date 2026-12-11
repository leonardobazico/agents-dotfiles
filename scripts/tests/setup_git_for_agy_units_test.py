import contextlib
import io
import os
import re
import unittest
from pathlib import Path

from git_config_test_support import WorkspaceTestCase, setup_git_for_agy


class SettingsAndRulesTests(WorkspaceTestCase):
    def test_format_read_rules_preserves_spaces_and_rejects_closing_paren(self):
        paths = [
            Path("/Users/test/my dotfiles/git config"),
            Path("/Users/test/.gitconfig"),
        ]

        rules = setup_git_for_agy.format_read_rules(paths)

        self.assertEqual(
            rules,
            [
                "read_file(/Users/test/my dotfiles/git config)",
                "read_file(/Users/test/.gitconfig)",
            ],
        )
        with self.assertRaises(ValueError):
            setup_git_for_agy.format_read_rules([Path("/Users/test/bad)path/config")])

    def test_load_settings_missing_and_valid(self):
        missing = self.root / "missing.json"
        self.assertEqual(setup_git_for_agy.load_settings(missing), {})

        valid = self.root / "valid.json"
        valid.write_text(
            '{"theme": "dark", "permissions": {"allow": ["a"]}}\n',
            encoding="utf-8",
        )
        self.assertEqual(
            setup_git_for_agy.load_settings(valid),
            {"theme": "dark", "permissions": {"allow": ["a"]}},
        )

    def test_load_settings_rejects_invalid_json_or_schema(self):
        cases = [
            "{not json",
            '["not", "an", "object"]',
            '{"permissions": "wrong"}',
            '{"permissions": null}',
            '{"permissions": {"allow": "wrong"}}',
            '{"permissions": {"allow": null}}',
        ]
        for idx, payload in enumerate(cases):
            path = self.root / f"bad-{idx}.json"
            path.write_text(payload, encoding="utf-8")
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    setup_git_for_agy.load_settings(path)

    def test_compute_missing_rules_filters_existing_preserving_order(self):
        settings = {"permissions": {"allow": ["read_file(/a)", "read_file(/b)"]}}
        rules = ["read_file(/b)", "read_file(/c)", "read_file(/a)", "read_file(/d)"]

        missing = setup_git_for_agy.compute_missing_rules(settings, rules)

        self.assertEqual(missing, ["read_file(/c)", "read_file(/d)"])

    def test_select_additions_prompts_per_entry_and_aborts_on_eof(self):
        settings_path = self.root / "settings.json"
        rules = ["read_file(/a)", "read_file(/b)", "read_file(/c)"]
        answers = iter(["y", "n", " YES "])
        prompts: list[str] = []
        stdout = io.StringIO()

        with contextlib.redirect_stdout(stdout):
            selected = setup_git_for_agy.select_additions(
                settings_path,
                rules,
                lambda prompt: prompts.append(prompt) or next(answers),
            )

        self.assertEqual(selected, ["read_file(/a)", "read_file(/c)"])
        self.assertEqual(len(prompts), 3)
        self.assertIn("read_file(/b)", prompts[1])
        output = stdout.getvalue()
        self.assertIn(str(settings_path), output)
        self.assertIn("Antigravity", output)

        with contextlib.redirect_stdout(io.StringIO()):
            declined = setup_git_for_agy.select_additions(
                settings_path, rules[:2], lambda _p: ""
            )
        self.assertEqual(declined, [])

        calls = 0

        def eof_on_second(_prompt: str) -> str:
            nonlocal calls
            calls += 1
            if calls == 1:
                return "y"
            raise EOFError

        with contextlib.redirect_stdout(io.StringIO()):
            aborted = setup_git_for_agy.select_additions(
                settings_path, rules[:2], eof_on_second
            )
        self.assertEqual(aborted, [])

    def test_backup_settings_copies_exact_bytes_and_preserves_mode(self):
        target = self.root / "settings.json"
        raw = b'{\n  "key": "caf\xc3\xa9"\n}\n'
        target.write_bytes(raw)
        os.chmod(target, 0o600)

        backup = setup_git_for_agy.backup_settings(target)

        self.assertRegex(backup.name, re.compile(r"^settings\.bkp\d{8}T\d{6}Z\.json$"))
        self.assertEqual(backup.read_bytes(), raw)
        self.assertEqual(backup.stat().st_mode & 0o7777, 0o600)

    def test_write_settings_preserves_mode_and_unicode(self):
        target = self.root / "settings.json"
        target.write_text("{}\n", encoding="utf-8")
        os.chmod(target, 0o640)

        setup_git_for_agy.write_settings(
            target, {"label": "café", "permissions": {"allow": ["read_file(/a)"]}}
        )

        self.assertEqual(target.stat().st_mode & 0o7777, 0o640)
        text = target.read_text(encoding="utf-8")
        self.assertIn('"café"', text)


if __name__ == "__main__":
    unittest.main()
