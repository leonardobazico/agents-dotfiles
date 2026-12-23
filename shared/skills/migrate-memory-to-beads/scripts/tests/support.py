import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sources.claude import encode_directory_name  # noqa: E402

os.environ["BD_DISABLE_METRICS"] = "1"


def claude_project_name(path: Path) -> str:
    return encode_directory_name(str(path))


def git_environment() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run_git(*args: str) -> None:
    subprocess.run(["git", *args], check=True, env=git_environment())


def make_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    run_git("init", "-q", str(path))
    return path


def make_temporary_directory(test: unittest.TestCase) -> Path:
    directory = Path(tempfile.mkdtemp()).resolve()
    test.addCleanup(shutil.rmtree, directory)
    return directory


def make_claude_memory_dir(home: Path, repo: Path) -> Path:
    directory = home / ".claude" / "projects" / claude_project_name(repo) / "memory"
    directory.mkdir(parents=True)
    return directory


def add_beads_store(repo: Path, stealth: bool) -> None:
    (repo / ".beads").mkdir()
    if stealth:
        with (repo / ".git" / "info" / "exclude").open("a") as exclude:
            exclude.write(".beads/\n")
