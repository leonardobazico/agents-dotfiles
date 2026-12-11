import importlib
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

git_config_paths = importlib.import_module("git_config_paths")
setup_git_for_agy = importlib.import_module("setup_git_for_agy")


class WorkspaceTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.dotfiles = self.root / "dotfiles"
        self.dotfiles.mkdir()

    def write_file(self, path: Path, content: str = "") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def symlink_xdg_config(self, target: Path, xdg_root: Path | None = None) -> Path:
        base = xdg_root if xdg_root is not None else self.home / ".config"
        link = base / "git" / "config"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
        return link
