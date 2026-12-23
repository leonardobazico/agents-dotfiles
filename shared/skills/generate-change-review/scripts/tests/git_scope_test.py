import unittest

import support
from git_scope import EmptyDiffError, InvalidTargetError, TargetSpec, collect_changes


class GitScopeTests(unittest.TestCase):
    def test_commit_range_eliminates_reverted_churn_and_handles_renames(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "widget", initial_branch="develop")
        support.write_and_commit(
            repo,
            {"app.py": "x = 1\n", "cfg.yml": "a: 1\n", "old_name.py": "print(1)\n"},
            "init",
        )
        support.run_git(repo, "checkout", "-q", "-b", "feat/rate-limit")
        support.write_and_commit(
            repo,
            {"app.py": "x = 2\n", "cfg.yml": "a: 1\ntemp_flag: true\n"},
            "feat: add rate limit and temp flag",
        )
        support.run_git(repo, "mv", "old_name.py", "new_name.py")
        (repo / "cfg.yml").write_text("a: 1\n", encoding="utf-8")
        (repo / "tests").mkdir()
        (repo / "tests" / "app_test.py").write_text("assert True\n", encoding="utf-8")
        support.run_git(repo, "add", "-A")
        support.run_git(repo, "commit", "-q", "-m", "refactor: drop flag and rename")

        changes = collect_changes(repo, TargetSpec(mode="range", rev="develop..HEAD"))

        self.assertEqual(len(changes.commits), 2)
        paths = [f.path for f in changes.files]
        self.assertEqual(paths, ["app.py", "new_name.py", "tests/app_test.py"])
        self.assertIn("cfg.yml", changes.zero_net_diff_paths)
        self.assertNotIn("new_name.py", changes.zero_net_diff_paths)
        renamed = next(f for f in changes.files if f.path == "new_name.py")
        self.assertEqual(renamed.state, "renamed")
        self.assertTrue(renamed.lines)

    def test_triple_dot_range_excludes_base_side_commits(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "diverge", initial_branch="develop")
        support.write_and_commit(repo, {"base.py": "1\n"}, "init")
        support.run_git(repo, "checkout", "-q", "-b", "feat/branch")
        support.write_and_commit(repo, {"feat.py": "1\n"}, "feat commit")
        support.run_git(repo, "checkout", "-q", "develop")
        support.write_and_commit(repo, {"other.py": "1\n"}, "develop commit")
        support.run_git(repo, "checkout", "-q", "feat/branch")

        changes = collect_changes(repo, TargetSpec(mode="range", rev="develop...HEAD"))

        self.assertEqual([c.subject for c in changes.commits], ["feat commit"])
        self.assertEqual([f.path for f in changes.files], ["feat.py"])

    def test_counts_hunk_lines_starting_with_triple_plus_or_minus(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "inc", initial_branch="develop")
        support.write_and_commit(repo, {"calc.c": "--i;\n"}, "init")
        support.write_and_commit(repo, {"calc.c": "++i;\n"}, "switch to increment")

        changes = collect_changes(repo, TargetSpec(mode="range", rev="HEAD~1..HEAD"))

        self.assertEqual(changes.files[0].add, 1)
        self.assertEqual(changes.files[0].del_count, 1)

    def test_single_commit_handles_root_and_merge_commits(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "single", initial_branch="trunk")
        c1 = support.write_and_commit(repo, {"README.md": "hello\n"}, "initial")
        support.run_git(repo, "checkout", "-q", "-b", "side")
        support.write_and_commit(
            repo, {"src/mod.py": "def f():\n    return 1\n"}, "side"
        )
        support.run_git(repo, "checkout", "-q", "trunk")
        support.write_and_commit(repo, {"other.txt": "x\n"}, "trunk advance")
        support.run_git(repo, "merge", "-q", "--no-ff", "side", "-m", "merge side")
        merge_sha = support.run_git(repo, "rev-parse", "--short", "HEAD").strip()

        root_changes = collect_changes(repo, TargetSpec(mode="commit", rev=c1))
        merge_changes = collect_changes(repo, TargetSpec(mode="commit", rev=merge_sha))

        self.assertEqual([f.path for f in root_changes.files], ["README.md"])
        self.assertEqual(root_changes.files[0].state, "new")
        self.assertEqual([f.path for f in merge_changes.files], ["src/mod.py"])

    def test_special_filenames_shell_quoted_and_noprefix_safe(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "special", initial_branch="develop")
        support.run_git(repo, "config", "diff.noprefix", "true")
        support.write_and_commit(repo, {"base.txt": "1\n"}, "init")
        weird = "dir b/a $(id).py"
        support.write_and_commit(repo, {weird: "x = 1\n"}, "add weird file")

        changes = collect_changes(repo, TargetSpec(mode="range", rev="HEAD~1..HEAD"))

        self.assertEqual([f.path for f in changes.files], [weird])
        self.assertIn("'dir b/a $(id).py'", changes.files[0].diff_cmd)

    def test_binary_file_gets_binary_state_and_summary_line(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "binrepo", initial_branch="develop")
        support.write_and_commit(repo, {"a.txt": "1\n"}, "init")
        (repo / "icon.bin").write_bytes(b"\x00\x01\x02\xff\x00data")
        support.run_git(repo, "add", "icon.bin")
        support.run_git(repo, "commit", "-q", "-m", "add binary")

        changes = collect_changes(repo, TargetSpec(mode="range", rev="HEAD~1..HEAD"))

        self.assertEqual(changes.files[0].state, "binary")
        self.assertTrue(any("Binary" in line for line in changes.files[0].lines))

    def _make_staged_and_unstaged_repo(self, name: str, branch: str):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / name, initial_branch=branch)
        support.write_and_commit(repo, {"a.py": "1\n", "b.py": "1\n"}, "init")
        (repo / "a.py").write_text("2\n", encoding="utf-8")
        support.run_git(repo, "add", "a.py")
        (repo / "b.py").write_text("3\n", encoding="utf-8")
        return repo

    def test_staged_mode_reads_index_only_and_updates_snapshot_id(self):
        repo = self._make_staged_and_unstaged_repo("staged", "trunk")
        first = collect_changes(repo, TargetSpec(mode="staged"))
        (repo / "a.py").write_text("changed again\n", encoding="utf-8")
        support.run_git(repo, "add", "a.py")
        second = collect_changes(repo, TargetSpec(mode="staged"))

        self.assertEqual([f.path for f in first.files], ["a.py"])
        self.assertEqual(first.commits, ())
        self.assertNotEqual(first.snapshot_id, second.snapshot_id)

    def test_uncommitted_handles_untracked_and_staged_delete_recreate(self):
        repo = self._make_staged_and_unstaged_repo("dirty", "release/2")
        (repo / "new_file.py").write_text("print('hi')\n", encoding="utf-8")
        support.run_git(repo, "rm", "-q", "-f", "b.py")
        (repo / "b.py").write_text("recreated\n", encoding="utf-8")
        status_before = support.run_git(repo, "status", "--porcelain=v1", "-uall")

        changes = collect_changes(repo, TargetSpec(mode="uncommitted"))
        status_after = support.run_git(repo, "status", "--porcelain=v1", "-uall")

        self.assertEqual(status_before, status_after)
        paths = [f.path for f in changes.files]
        self.assertEqual(paths, ["a.py", "b.py", "new_file.py"])

    def test_rejects_option_like_revs_and_single_rev_range(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "badrev", initial_branch="develop")
        support.write_and_commit(repo, {"a.py": "1\n"}, "init")

        for spec in (
            TargetSpec(mode="range", rev="--output=/tmp/evil"),
            TargetSpec(mode="commit", rev="--stat"),
            TargetSpec(mode="range", rev="develop"),
        ):
            with self.subTest(spec=spec), self.assertRaises(InvalidTargetError):
                collect_changes(repo, spec)

    def test_empty_diff_raises_clear_error(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "clean", initial_branch="develop")
        support.write_and_commit(repo, {"a.py": "1\n"}, "init")

        with self.assertRaises(EmptyDiffError):
            collect_changes(repo, TargetSpec(mode="uncommitted"))


if __name__ == "__main__":
    unittest.main()
