import json
import subprocess
from pathlib import Path


class BeadsError(RuntimeError):
    pass


class BeadsStore:
    @classmethod
    def create(cls, repo: Path) -> "BeadsStore":
        return cls(repo, None)

    @classmethod
    def create_null(
        cls, repo: Path, memories: dict[str, str] | None = None
    ) -> "BeadsStore":
        return cls(repo, dict(memories or {}))

    def __init__(self, repo: Path, nulled_memories: dict[str, str] | None):
        self._repo = repo
        self._nulled_memories = nulled_memories
        self._writes: list[tuple[str, str, str]] = []

    def remember(self, key: str, text: str) -> None:
        self._writes.append(("remember", key, text))
        if self._nulled_memories is not None:
            self._nulled_memories[key] = text
            return
        self._run_bd(["remember", "--key", key, "--", text])

    def recall(self, key: str) -> str | None:
        if self._nulled_memories is not None:
            return self._nulled_memories.get(key)
        result = self._run_bd(["recall", key, "--json"], tolerate_exit_one=True)
        return self._stored_text(result)

    def track_writes(self) -> list[tuple[str, str, str]]:
        return list(self._writes)

    def _run_bd(self, args: list[str], tolerate_exit_one: bool = False):
        result = subprocess.run(
            ["bd", *args], cwd=self._repo, capture_output=True, text=True
        )
        if result.returncode == 0 or (tolerate_exit_one and result.returncode == 1):
            return result
        raise BeadsError(f"bd {args[0]} failed ({result.returncode}): {result.stderr}")

    @staticmethod
    def _stored_text(result: subprocess.CompletedProcess) -> str | None:
        try:
            answer = json.loads(result.stdout)
            found = answer["found"]
        except (ValueError, KeyError, TypeError) as error:
            raise BeadsError(
                f"bd recall unparseable: {result.stderr or result.stdout}"
            ) from error
        if found:
            return answer["value"]
        return None
