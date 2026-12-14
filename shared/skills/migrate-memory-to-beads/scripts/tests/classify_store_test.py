import unittest

import support  # noqa: F401
from inventory import classify_store
from support import add_beads_store, make_repo, make_temporary_directory, run_git


class ClassifyStoreTests(unittest.TestCase):
    def setUp(self):
        self.root = make_temporary_directory(self)

    def test_non_git_directory_is_none(self):
        plain = self.root / "plain"
        plain.mkdir()
        self.assertEqual("none", classify_store(plain))

    def test_repo_without_beads_is_none(self):
        self.assertEqual("none", classify_store(make_repo(self.root / "r")))

    def test_repo_with_beads_is_shared(self):
        shared = make_repo(self.root / "shared")
        add_beads_store(shared, stealth=False)
        self.assertEqual("shared", classify_store(shared))

    def test_excluded_beads_is_stealth(self):
        stealth = make_repo(self.root / "stealth")
        add_beads_store(stealth, stealth=True)
        self.assertEqual("stealth", classify_store(stealth))

    def test_beads_ignored_by_gitignore_is_stealth(self):
        repo = make_repo(self.root / "ignored")
        add_beads_store(repo, stealth=False)
        (repo / ".gitignore").write_text(".beads/\n")
        self.assertEqual("stealth", classify_store(repo))

    def test_worktree_of_stealth_repo_is_stealth(self):
        main = make_repo(self.root / "main")
        add_beads_store(main, stealth=True)
        git = ["-C", str(main), "-c", "user.name=t", "-c", "user.email=t@t"]
        run_git(*git, "commit", "-q", "--allow-empty", "-m", "i")
        worktree = self.root / "wt"
        run_git(*git, "worktree", "add", "-q", str(worktree))
        (worktree / ".beads").mkdir()
        self.assertEqual("stealth", classify_store(worktree))


if __name__ == "__main__":
    unittest.main()
