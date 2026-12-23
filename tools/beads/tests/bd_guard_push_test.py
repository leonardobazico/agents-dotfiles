import time
import unittest

from bd_guard_test import run_guard_on_command


class BdGuardPushTests(unittest.TestCase):
    def test_blocks_direct_pushes(self):
        commands = [
            "bd dolt push",
            "bd dolt push --remote private --no-adopt",
            "bd sync",
            "cd x && bd sync --remote private",
            "bd ready\nbd dolt push",
            "FOO=1 /opt/homebrew/bin/bd dolt push",
            'bd -C "my dir" dolt push',
            "bd --json dolt --quiet push",
            "bd dolt \\\n  push",
            'bd "dolt" push',
            "rtk bd dolt push",
            "if true; then bd sync; fi",
            'bash -lc "bd dolt push"',
            "echo `bd sync`",
            "echo $(bd sync)",
            "cat <<'EOF'\ntext\nEOF\nbd sync",
            "bash <<'EOF'\nbd dolt push\nEOF",
            'bash --login -c "bd -C \\"my dir\\" dolt push"',
            "bd federation sync",
            "timeout 30 bd dolt push",
            "sudo -u me bd sync",
            "! bd sync",
            "env -u BEADS_DIR bd dolt push",
            "rtk proxy bd dolt push",
            "case x in x) bd sync;; esac",
            "ls # list\nbd sync",
            "# don't wait\nbd dolt push",
            'echo "# done" && bd dolt push',
            'bash -ce "bd dolt push"',
            "env SHELL=/bin/bash bd sync",
            "env -C sub bd sync",
            "sudo -n bd dolt push",
            "xargs -n 1 bd sync",
            'bash -o pipefail -c "bd dolt push"',
            'bash -euo pipefail -c "bd dolt push"',
            "cat <<'EOF' | bash\nbd dolt push\nEOF",
        ]
        for command in commands:
            with self.subTest(command=command):
                result = run_guard_on_command(command)
                self.assertEqual(2, result.returncode)
                self.assertIn("blocked a direct beads push", result.stderr)

    def test_allows_everything_else(self):
        commands = [
            "make beads-push",
            "tools/beads/beads-push.sh",
            "bd dolt pull",
            "bd dolt remote list",
            "bd list --json sync",
            "bd --json create sync",
            'bd create "Block bd dolt push"',
            'git commit -m "docs: explain bd dolt push; bd sync too"',
            "git commit -F - <<'EOF'\nfix: x\n\nbd sync also pushes\nEOF",
            'grep -rn "bd dolt push" tools',
            "bd ready; git push",
            "bd dolt push --help",
            "bd sync -h",
            "git commit -F - <<\\EOF\nfix: x\n\nbd sync also pushes\nEOF",
            "git commit -F - <<'END-MSG'\nbd sync also pushes\nEND-MSG",
            "git commit -F - <<'NOTE'\nNOTE: x\nbd sync also pushes\nNOTE",
            "ls # note; bd sync",
            "rtk grep -rn bd sync",
            "sudo -n echo bd sync",
            "cat > notes.txt <<'EOF'\nbd sync\nline \\\nEOF",
            "if true; then echo bd sync; fi",
            "cat > push.sh <<'EOF'\nbd dolt push\nEOF",
            "git commit -m 'fix sh hook' -F - <<'EOF'\nbd sync\nEOF",
            'bash -c "echo \\"a; bd sync\\""',
            'git commit -m "unbalanced',
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(0, run_guard_on_command(command).returncode)

    def test_answers_quickly_on_repeated_flags(self):
        started = time.monotonic()
        run_guard_on_command("bd " + "-C " * 40 + "status")
        self.assertLess(time.monotonic() - started, 5)


if __name__ == "__main__":
    unittest.main()
