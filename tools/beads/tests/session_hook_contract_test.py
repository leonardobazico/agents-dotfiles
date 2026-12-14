import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[3]
REAL_BD = shutil.which("bd")
BEADS_BIN = REPO / "tools/beads/bin"


def session_hook_commands() -> dict[str, str]:
    claude = json.loads((REPO / "harnesses/claude/settings.json").read_text())
    codex = json.loads((REPO / "harnesses/codex/hooks.json").read_text())
    antigravity = json.loads((REPO / "tools/beads/antigravity/hooks.json").read_text())
    return {
        "claude": claude["hooks"]["SessionStart"][0]["hooks"][1]["command"],
        "codex": codex["hooks"]["SessionStart"][0]["hooks"][0]["command"],
        "antigravity": antigravity["beads"]["SessionStart"][0]["command"],
    }


CODEX_COMPACTION_EVENTS = ("PreCompact", "PostCompact", "UserPromptSubmit")


def codex_hook_command(event: str) -> str:
    codex = json.loads((REPO / "harnesses/codex/hooks.json").read_text())
    return codex["hooks"][event][0]["hooks"][0]["command"]


def run_hook(command: str, cwd: str, home: str, path: str | None = None):
    env = {**os.environ, "HOME": home, "XDG_CONFIG_HOME": home, "CODEX_HOME": home}
    if path is not None:
        env["PATH"] = path
    return subprocess.run(
        ["/bin/bash", "-c", command],
        input="{}",
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


def added_context(stdout: str, harness: str = "claude") -> str:
    if not stdout.strip():
        return ""
    payload = json.loads(stdout)
    if harness == "antigravity":
        return payload["injectSteps"][0]["systemMessage"]["systemMessage"]
    return payload["hookSpecificOutput"]["additionalContext"]


def with_beads_bin(path: str | None) -> str:
    return f"{BEADS_BIN}{os.pathsep}{path if path is not None else os.environ['PATH']}"


class SessionHookContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.home = str(self.root / "home")
        os.mkdir(self.home)

    def make_dir(self, name: str, git: bool = False) -> str:
        path = self.root / name
        path.mkdir(parents=True)
        if git:
            subprocess.run(["git", "init", "-q", str(path)], check=True)
        return str(path)

    def assert_adds_no_context(self, result, harness: str = "claude"):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(added_context(result.stdout, harness), "")

    def run_harness_hook(self, harness: str, command: str, cwd: str, path=None):
        if harness == "antigravity":
            path = with_beads_bin(path)
        return run_hook(command, cwd, self.home, path)

    def test_every_harness_commits_a_session_start_hook(self):
        self.assertEqual(
            set(session_hook_commands()), {"claude", "codex", "antigravity"}
        )

    def test_hook_adds_no_context_without_bd(self):
        empty_path = self.make_dir("empty-path")
        for harness, command in session_hook_commands().items():
            with self.subTest(harness=harness):
                result = run_hook(command, self.root.as_posix(), self.home, empty_path)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_antigravity_prime_adds_no_context_when_bd_is_missing(self):
        python_only = self.make_dir("python-only")
        os.symlink(shutil.which("python3"), os.path.join(python_only, "python3"))
        path = f"{BEADS_BIN}{os.pathsep}{python_only}"
        result = run_hook(
            session_hook_commands()["antigravity"],
            self.root.as_posix(),
            self.home,
            path,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def init_stealth_beads_project(self) -> str:
        repo = self.make_dir("project", git=True)
        subprocess.run(
            ["bd", "init", "--stealth", "--skip-hooks", "--skip-agents"],
            cwd=repo,
            env={**os.environ, "HOME": self.home, "XDG_CONFIG_HOME": self.home},
            check=True,
            capture_output=True,
        )
        return repo

    def test_codex_compaction_hooks_add_no_context_without_bd(self):
        empty_path = self.make_dir("empty-path")
        for event in CODEX_COMPACTION_EVENTS:
            with self.subTest(event=event):
                result = run_hook(
                    codex_hook_command(event),
                    self.root.as_posix(),
                    self.home,
                    empty_path,
                )
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_codex_compaction_hooks_add_no_context_outside_a_beads_project(self):
        for kind, cwd in (
            ("git", self.make_dir("plain-git", git=True)),
            ("non-git", self.make_dir("plain-dir")),
        ):
            for event in CODEX_COMPACTION_EVENTS:
                with self.subTest(kind=kind, event=event):
                    result = run_hook(codex_hook_command(event), cwd, self.home)
                    self.assert_adds_no_context(result, "codex")

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_codex_restores_context_on_the_first_prompt_after_compaction(self):
        repo = self.init_stealth_beads_project()
        run_hook(codex_hook_command("PostCompact"), repo, self.home)
        result = run_hook(codex_hook_command("UserPromptSubmit"), repo, self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(added_context(result.stdout, "codex"), "")

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_hook_adds_no_context_outside_a_beads_project(self):
        for kind, cwd in (
            ("git", self.make_dir("plain-git", git=True)),
            ("non-git", self.make_dir("plain-dir")),
        ):
            for harness, command in session_hook_commands().items():
                with self.subTest(harness=harness, kind=kind):
                    self.assert_adds_no_context(
                        self.run_harness_hook(harness, command, cwd), harness
                    )

    @unittest.skipUnless(REAL_BD, "bd not installed")
    def test_hook_emits_context_in_a_beads_subdirectory(self):
        repo = self.init_stealth_beads_project()
        nested = pathlib.Path(repo, "sub", "dir")
        nested.mkdir(parents=True)
        for harness, command in session_hook_commands().items():
            with self.subTest(harness=harness):
                result = self.run_harness_hook(harness, command, str(nested))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotEqual(added_context(result.stdout, harness), "")


if __name__ == "__main__":
    unittest.main()
