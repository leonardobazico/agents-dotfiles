import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


class RepositoryError(RuntimeError):
    pass


@dataclass(frozen=True)
class MemoryEntry:
    id: str
    source_path: Path
    metadata: dict[str, str]
    text: str

    def to_json(self) -> dict:
        return {**asdict(self), "source_path": str(self.source_path)}


def run_git(directory: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(directory), *args], capture_output=True, text=True
    )


def find_repo_root(directory: Path) -> Path:
    result = run_git(directory, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        raise RepositoryError(f"not a git repository: {directory}")
    return Path(result.stdout.strip())


def ignores_beads(repo: Path) -> bool:
    ignored = run_git(repo, "check-ignore", "-q", "--no-index", ".beads/config.yaml")
    return ignored.returncode == 0


def classify_store(repo: Path) -> str:
    if not (repo / ".beads").is_dir():
        return "none"
    return "stealth" if ignores_beads(repo) else "shared"
