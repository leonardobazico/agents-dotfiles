import io
import os
import unittest

from git_config_test_support import WorkspaceTestCase, git_config_paths


class CollectGitConfigPathsTests(WorkspaceTestCase):
    def test_non_symlink_home_gitconfig_without_includes_returns_empty(self):
        self.write_file(self.home / ".gitconfig", "[user]\n\tname = Test\n")
        self.assertEqual(git_config_paths.collect_git_config_paths(self.home), [])

    def test_symlinked_home_gitconfig_returns_real_path(self):
        real = self.write_file(self.dotfiles / "gitconfig", "[user]\n\tname = Test\n")
        (self.home / ".gitconfig").symlink_to(real)
        self.assertEqual(
            git_config_paths.collect_git_config_paths(self.home), [real.resolve()]
        )

    def test_symlinked_default_xdg_git_config_returns_real_path(self):
        real = self.write_file(self.dotfiles / "xdg-config", "[user]\n\tname = XDG\n")
        self.symlink_xdg_config(real)
        self.assertEqual(
            git_config_paths.collect_git_config_paths(self.home), [real.resolve()]
        )

    def test_symlinked_custom_xdg_config_home_returns_real_path(self):
        custom_xdg = self.root / "custom-xdg"
        real = self.write_file(self.dotfiles / "custom-config", "[core]\n")
        self.symlink_xdg_config(real, xdg_root=custom_xdg)
        result = git_config_paths.collect_git_config_paths(
            self.home, xdg_config_home=custom_xdg
        )
        self.assertEqual(result, [real.resolve()])

    def test_non_symlink_custom_xdg_config_home_returns_real_path(self):
        custom_xdg = self.root / "custom-xdg"
        real = self.write_file(custom_xdg / "git" / "config", "[core]\n")
        result = git_config_paths.collect_git_config_paths(
            self.home, xdg_config_home=custom_xdg
        )
        self.assertEqual(result, [real.resolve()])

    def test_symlinked_dot_config_directory_returns_real_config_path(self):
        real_config_dir = self.dotfiles / "dot-config"
        real_config = self.write_file(real_config_dir / "git" / "config", "[core]\n")
        (self.home / ".config").symlink_to(real_config_dir)

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(result, [real_config.resolve()])

    def test_folded_directory_symlink_returns_config_in_real_dir(self):
        real_dir = self.dotfiles / "git-dir"
        real_config = self.write_file(real_dir / "config", "[core]\n")
        (self.home / ".config").mkdir(parents=True)
        (self.home / ".config" / "git").symlink_to(real_dir)

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(result, [real_config.resolve()])

    def test_multi_hop_symlink_chain_returns_final_real_path(self):
        real = self.write_file(self.dotfiles / "final-gitconfig", "[core]\n")
        hop = self.dotfiles / "hop-gitconfig"
        hop.symlink_to(real)
        (self.home / ".gitconfig").symlink_to(hop)

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(result, [real.resolve()])

    def test_deduplicates_when_home_and_xdg_resolve_to_same_file(self):
        real = self.write_file(self.dotfiles / "shared-gitconfig", "[core]\n")
        (self.home / ".gitconfig").symlink_to(real)
        self.symlink_xdg_config(real)

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(result, [real.resolve()])

    def test_aliases_sharing_target_resolve_relative_includes_from_both_parents(self):
        home_extra = self.write_file(self.home / "extra.gitconfig", "[core]\n")
        xdg_extra = self.write_file(
            self.home / ".config" / "git" / "extra.gitconfig", "[core]\n"
        )
        real = self.write_file(
            self.dotfiles / "shared.gitconfig",
            "[include]\n\tpath = extra.gitconfig\n",
        )
        (self.home / ".gitconfig").symlink_to(real)
        self.symlink_xdg_config(real)

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(
            result,
            [real.resolve(), home_extra.resolve(), xdg_extra.resolve()],
        )

    def test_relative_include_resolves_against_opened_symlink_parent_not_target(self):
        from_opened_parent = self.write_file(
            self.home / "extra.gitconfig", "[user]\n\temail = opened@example.com\n"
        )
        self.write_file(
            self.dotfiles / "extra.gitconfig", "[user]\n\temail = target@example.com\n"
        )
        real_main = self.write_file(
            self.dotfiles / "gitconfig",
            "[include]\n\tpath = extra.gitconfig\n",
        )
        (self.home / ".gitconfig").symlink_to(real_main)

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(result, [real_main.resolve(), from_opened_parent.resolve()])

    def test_recursive_includes_and_include_if_with_tilde_and_relative_order(self):
        nested = self.write_file(self.home / "sub" / "nested.gitconfig", "[core]\n")
        tilde_inc = self.write_file(
            self.home / "tilde.gitconfig",
            "[include]\n\tpath = sub/nested.gitconfig\n",
        )
        work_inc = self.write_file(self.dotfiles / "work.gitconfig", "[user]\n")
        self.write_file(
            self.home / ".gitconfig",
            (
                "[include]\n"
                "\tpath = ~/tilde.gitconfig\n"
                '[includeIf "gitdir:~/work/"]\n'
                f"\tpath = {work_inc}\n"
            ),
        )

        result = git_config_paths.collect_git_config_paths(self.home)

        self.assertEqual(
            result,
            [tilde_inc.resolve(), nested.resolve(), work_inc.resolve()],
        )

    def test_broken_symlink_directory_and_unreadable_targets_warn_and_skip(self):
        broken = self.home / "broken.gitconfig"
        broken.symlink_to(self.dotfiles / "does-not-exist")
        dir_target = self.home / "as-dir"
        dir_target.mkdir()
        unreadable = self.write_file(self.home / "unreadable.gitconfig", "[core]\n")
        os.chmod(unreadable, 0o000)
        self.addCleanup(lambda: os.chmod(unreadable, 0o600))
        ok = self.write_file(self.home / "ok.gitconfig", "[core]\n")

        self.write_file(
            self.home / ".gitconfig",
            (
                "[include]\n"
                "\tpath = broken.gitconfig\n"
                "\tpath = as-dir\n"
                "\tpath = unreadable.gitconfig\n"
                "\tpath = ok.gitconfig\n"
            ),
        )
        stderr = io.StringIO()

        result = git_config_paths.collect_git_config_paths(self.home, stderr=stderr)

        self.assertEqual(result, [ok.resolve()])
        output = stderr.getvalue()
        self.assertIn("broken.gitconfig", output)
        self.assertIn("as-dir", output)
        self.assertIn("unreadable.gitconfig", output)

    def test_cyclic_includes_terminate_and_missing_includes_skip_silently(self):
        a = self.write_file(
            self.home / "a.gitconfig",
            "[include]\n\tpath = b.gitconfig\n\tpath = missing.gitconfig\n",
        )
        b = self.write_file(
            self.home / "b.gitconfig",
            "[include]\n\tpath = a.gitconfig\n",
        )
        sub_self = self.write_file(
            self.home / "sub" / "self.gitconfig",
            "[include]\n\tpath = ../sub/self.gitconfig\n",
        )
        self.write_file(
            self.home / ".gitconfig",
            "[include]\n\tpath = a.gitconfig\n\tpath = sub/self.gitconfig\n",
        )
        stderr = io.StringIO()

        result = git_config_paths.collect_git_config_paths(self.home, stderr=stderr)

        self.assertEqual(result, [a.resolve(), b.resolve(), sub_self.resolve()])
        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
