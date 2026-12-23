import unittest

import support
from output_path import UnignoredOutputError, build_slug, resolve_output_path


class OutputPathTests(unittest.TestCase):
    def test_uses_existing_gitignored_scratch_dir_when_present(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "demo", initial_branch="develop")
        support.write_and_commit(repo, {".gitignore": ".scratches/\n"}, "ignore")
        (repo / ".scratches").mkdir()

        path = resolve_output_path(
            repo,
            slug="develop-to-feat-auth",
            explicit=None,
            temp_root=root / "tmp",
        )

        self.assertEqual(path, repo / ".scratches" / "develop-to-feat-auth-review.html")

    def test_falls_back_to_temp_when_ignored_dir_does_not_exist(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "demo-app", initial_branch="develop")
        support.write_and_commit(repo, {".gitignore": ".scratches/\n"}, "ignore")

        path = resolve_output_path(
            repo,
            slug="uncommitted",
            explicit=None,
            temp_root=root / "tmp",
        )

        self.assertTrue(path.is_relative_to(root / "tmp"))
        self.assertFalse((repo / ".scratches").exists())

    def test_explicit_tracked_and_force_added_ignored_paths_are_refused(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "demo", initial_branch="develop")
        support.write_and_commit(repo, {".gitignore": ".scratches/\n"}, "ignore")
        (repo / ".scratches").mkdir()
        force_file = repo / ".scratches" / "tracked.html"
        force_file.write_text("keep\n", encoding="utf-8")
        support.run_git(repo, "add", "-f", ".scratches/tracked.html")
        support.run_git(repo, "commit", "-q", "-m", "force add ignored file")

        with self.assertRaises(UnignoredOutputError):
            resolve_output_path(
                repo, slug="x", explicit=repo / "review.html", temp_root=root / "tmp"
            )
        with self.assertRaises(UnignoredOutputError):
            resolve_output_path(
                repo, slug="x", explicit=force_file, temp_root=root / "tmp"
            )

    def test_temp_root_inside_repo_is_refused(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "demo", initial_branch="develop")
        support.write_and_commit(repo, {"README.md": "hi\n"}, "init")

        with self.assertRaises(UnignoredOutputError):
            resolve_output_path(
                repo, slug="x", explicit=None, temp_root=repo / "unignored-tmp"
            )

    def test_symlink_destination_is_refused(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "demo", initial_branch="develop")
        support.write_and_commit(repo, {"README.md": "hi\n"}, "init")
        target = root / "victim.txt"
        target.write_text("secret\n", encoding="utf-8")
        link = root / "out.html"
        link.symlink_to(target)

        with self.assertRaises(UnignoredOutputError):
            resolve_output_path(repo, slug="x", explicit=link, temp_root=root / "tmp")

    def test_explicit_outside_or_ignored_untracked_path_is_accepted(self):
        root = support.make_temp_dir(self)
        repo = support.make_repo(root / "demo", initial_branch="develop")
        support.write_and_commit(repo, {".gitignore": "local-reviews/\n"}, "init")

        ignored = resolve_output_path(
            repo,
            slug="x",
            explicit=repo / "local-reviews" / "out.html",
            temp_root=root / "tmp",
        )
        outside = resolve_output_path(
            repo, slug="x", explicit=root / "outside.html", temp_root=root / "tmp"
        )

        self.assertEqual(ignored, repo / "local-reviews" / "out.html")
        self.assertEqual(outside, root / "outside.html")

    def test_slug_sanitizes_branch_and_range_characters(self):
        self.assertEqual(
            build_slug("develop..feat/rate-limiter"), "develop-to-feat-rate-limiter"
        )
        self.assertEqual(build_slug("release/2.4"), "release-2.4")


if __name__ == "__main__":
    unittest.main()
