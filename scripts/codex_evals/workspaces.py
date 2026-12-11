import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path

from codex_evals.processes import Process, StubbedProcess

NULL_WORKSPACE = "/nonexistent/codex-eval-workspace"
# --no-verify: the throwaway clone would otherwise run the evaluated repo's hooks.
EVAL_COMMIT = [
    "-c",
    "user.name=eval",
    "-c",
    "user.email=eval@example.invalid",
    "commit",
    "--quiet",
    "--no-verify",
    "--allow-empty",
    "-am",
    "chore: prepare eval workspace",
]


def remove_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
        return
    path.unlink(missing_ok=True)


class WorkspaceFiles:
    @classmethod
    def create(cls):
        return cls(
            lambda: tempfile.TemporaryDirectory(prefix="codex-eval-"), remove_path
        )

    @classmethod
    def create_null(cls):
        return cls(lambda: nullcontext(NULL_WORKSPACE), lambda _path: None)

    def __init__(self, make_directory, remove):
        self.make_directory = make_directory
        self.remove = remove


class EvalWorkspace:
    @classmethod
    def create(cls):
        return cls(Process.create(), WorkspaceFiles.create())

    @classmethod
    def create_null(cls):
        return cls(StubbedProcess([""]), WorkspaceFiles.create_null())

    def __init__(self, process, files: WorkspaceFiles):
        self.process = process
        self.files = files
        self.preparations: list[dict] = []

    @contextmanager
    def prepare(
        self, source: Path, hidden: list[Path], revision: str
    ) -> Iterator[Path]:
        with self.files.make_directory() as directory:
            clone = Path(directory)
            self.clone_without_origin(source, clone)
            self.process.run(
                ["git", "-C", str(clone), "reset", "--quiet", "--hard", revision]
            )
            self.commit_hidden_path_removal(clone, hidden)
            self.preparations.append(
                {
                    "source": source,
                    "workspace": clone,
                    "hidden": list(hidden),
                    "revision": revision,
                }
            )
            yield clone

    def clone_without_origin(self, source: Path, clone: Path) -> None:
        self.process.run(
            ["git", "clone", "--quiet", "--no-tags", str(source), str(clone)]
        )
        self.process.run(["git", "-C", str(clone), "remote", "remove", "origin"])

    def commit_hidden_path_removal(self, clone: Path, hidden: list[Path]) -> None:
        for relative in hidden:
            self.files.remove(clone / relative)
        self.process.run(["git", "-C", str(clone), *EVAL_COMMIT])

    def track_preparations(self) -> list[dict]:
        return self.preparations
