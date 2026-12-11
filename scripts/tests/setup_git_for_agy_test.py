import contextlib
import io
import json
import os
import unittest
from pathlib import Path

from git_config_test_support import (
    SCRIPTS_DIR,
    WorkspaceTestCase,
    setup_git_for_agy,
)


class MainTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.settings_path = self.home / ".gemini" / "antigravity-cli" / "settings.json"
        self.env = {"HOME": str(self.home)}

    def _symlink_gitconfig(
        self, name: str = "gitconfig", content: str = "[core]\n"
    ) -> Path:
        real = self.write_file(self.dotfiles / name, content)
        link = self.home / ".gitconfig"
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(real)
        return real

    def _write_allow(self, rules: list[str]) -> None:
        self.write_file(
            self.settings_path, json.dumps({"permissions": {"allow": rules}}) + "\n"
        )

    def _backups(self, directory: Path | None = None) -> list[Path]:
        target_dir = directory if directory is not None else self.settings_path.parent
        return list(target_dir.glob("settings.bkp*Z.json"))

    def _run_main(self, prompt_fn=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = setup_git_for_agy.main(
                env=self.env,
                prompt_fn=prompt_fn or (lambda _p: "n"),
            )
        return code, stdout.getvalue(), stderr.getvalue()

    def test_noop_when_no_external_paths_or_already_present(self):
        self.write_file(self.home / ".gitconfig", "[user]\n\tname = Test\n")
        self.write_file(self.settings_path, '{"theme": "dark"}\n')
        prompts: list[str] = []

        code, out, _ = self._run_main(prompt_fn=lambda p: prompts.append(p) or "y")
        self.assertEqual(code, 0)
        self.assertEqual(prompts, [])
        self.assertIn("No external git config paths", out)
        self.assertEqual(self._backups(), [])
        self.assertEqual(self.settings_path.read_text("utf-8"), '{"theme": "dark"}\n')

        real = self._symlink_gitconfig()
        self._write_allow([f"read_file({real.resolve()})"])
        code, out, _ = self._run_main(prompt_fn=lambda p: prompts.append(p) or "y")
        self.assertEqual(code, 0)
        self.assertEqual(prompts, [])
        self.assertIn("already configured", out)
        self.assertEqual(self._backups(), [])

    def test_partial_selection_writes_only_accepted_entries_in_one_backup(self):
        extra = self.write_file(self.dotfiles / "extra.gitconfig", "[core]\n")
        real_git = self._symlink_gitconfig(content=f"[include]\n\tpath = {extra}\n")
        self.write_file(self.settings_path, '{"theme": "dark"}\n')
        answers = iter(["y", "n"])

        code, _, _ = self._run_main(prompt_fn=lambda _p: next(answers))
        self.assertEqual(code, 0)
        self.assertEqual(len(self._backups()), 1)
        self.assertEqual(
            json.loads(self.settings_path.read_text("utf-8")),
            {
                "theme": "dark",
                "permissions": {"allow": [f"read_file({real_git.resolve()})"]},
            },
        )
        prompts: list[str] = []
        code2, _, _ = self._run_main(prompt_fn=lambda p: prompts.append(p) or "n")
        self.assertEqual(code2, 0)
        self.assertEqual(len(prompts), 1)
        self.assertIn(str(extra.resolve()), prompts[0])

    def test_declined_confirmation_leaves_settings_untouched(self):
        self._symlink_gitconfig()
        original = '{"theme": "dark"}\n'
        self.write_file(self.settings_path, original)

        for response in ("n", "", EOFError):
            with self.subTest(response=response):

                def prompt_fn(_p: str, resp=response) -> str:
                    if resp is EOFError:
                        raise EOFError
                    return resp

                code, out, _ = self._run_main(prompt_fn=prompt_fn)
                self.assertEqual(code, 0)
                self.assertIn("No entries selected", out)
                self.assertEqual(self.settings_path.read_text("utf-8"), original)
                self.assertEqual(self._backups(), [])

    def test_accepted_confirmation_reloads_concurrent_edit_backs_up_and_merges(self):
        real = self._symlink_gitconfig()
        self.write_file(self.settings_path, '{"theme": "dark"}\n')
        concurrent = '{"theme": "light", "concurrent": true}\n'

        def accept_after_edit(_prompt: str) -> str:
            self.settings_path.write_text(concurrent, encoding="utf-8")
            return "y"

        code, _, _ = self._run_main(prompt_fn=accept_after_edit)
        self.assertEqual(code, 0)
        backups = self._backups()
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text("utf-8"), concurrent)
        self.assertEqual(
            json.loads(self.settings_path.read_text("utf-8")),
            {
                "theme": "light",
                "concurrent": True,
                "permissions": {"allow": [f"read_file({real.resolve()})"]},
            },
        )
        prompts: list[str] = []
        code2, _, _ = self._run_main(prompt_fn=lambda p: prompts.append(p) or "y")
        self.assertEqual(code2, 0)
        self.assertEqual(prompts, [])

    def test_symlinked_settings_updates_target_preserving_symlink(self):
        real_git = self._symlink_gitconfig()
        real_settings = self.write_file(
            self.dotfiles / "agy-settings.json", '{"keep": 1}\n'
        )
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.symlink_to(real_settings)

        code, _, _ = self._run_main(prompt_fn=lambda _p: "y")
        self.assertEqual(code, 0)
        self.assertTrue(self.settings_path.is_symlink())
        self.assertEqual(self.settings_path.resolve(), real_settings.resolve())
        self.assertEqual(len(self._backups(real_settings.parent)), 1)
        self.assertEqual(self._backups(), [])
        self.assertEqual(
            json.loads(real_settings.read_text("utf-8")),
            {"keep": 1, "permissions": {"allow": [f"read_file({real_git.resolve()})"]}},
        )

    def test_concurrent_removal_does_not_add_unconfirmed_rule(self):
        extra = self.write_file(self.dotfiles / "extra.gitconfig", "[core]\n")
        real_git = self._symlink_gitconfig(content=f"[include]\n\tpath = {extra}\n")
        self._write_allow([f"read_file({real_git.resolve()})"])

        def remove_existing(_prompt: str) -> str:
            self._write_allow([])
            return "y"

        code, _, _ = self._run_main(prompt_fn=remove_existing)
        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(self.settings_path.read_text("utf-8")),
            {"permissions": {"allow": [f"read_file({extra.resolve()})"]}},
        )

    def test_missing_settings_creates_parent_without_backup(self):
        real_git = self._symlink_gitconfig()
        code, _, _ = self._run_main(prompt_fn=lambda _p: "y")
        self.assertEqual(code, 0)
        self.assertTrue(self.settings_path.exists())
        self.assertEqual(self._backups(), [])
        self.assertEqual(
            json.loads(self.settings_path.read_text("utf-8")),
            {"permissions": {"allow": [f"read_file({real_git.resolve()})"]}},
        )

    def test_invalid_rule_path_or_invalid_settings_returns_1_and_writes_nothing(self):
        cases = [("bad)git", '{"theme": "dark"}\n'), ("good-git", "{broken json")]
        for name, content in cases:
            with self.subTest(name=name):
                self._symlink_gitconfig(name=name)
                self.write_file(self.settings_path, content)
                code, _, err = self._run_main(prompt_fn=lambda _p: "y")
                self.assertEqual(code, 1)
                self.assertTrue(err)
                self.assertEqual(self.settings_path.read_text("utf-8"), content)

    def test_script_is_executable(self):
        self.assertTrue(os.access(SCRIPTS_DIR / "setup_git_for_agy.py", os.X_OK))


if __name__ == "__main__":
    unittest.main()
