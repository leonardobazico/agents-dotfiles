# beads

## Verified behavior

Probed on 2026-12-13 with `bd version 1.3.4 (Homebrew)`. Every probe ran with `HOME`, `CODEX_HOME`, and
`XDG_CONFIG_HOME` pointed at fresh temp directories.

### (a) `bd prime --hook-json` outside a beads repo

| Command | Where | Exit | Stdout |
| -- | -- | -- | -- |
| `bd prime --hook-json` | `$HOME` and a git repo without `.beads/` | 0 | `{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":""}}` |
| `echo '{}' \| bd codex-hook SessionStart` | `$HOME` and a git repo without `.beads/` | 0 | nothing (0 bytes stdout and stderr) |

Verdict: no wrapper. Outside a beads project `bd prime --hook-json` exits 0 with an empty-context SessionStart envelope,
which adds no context. Hook contract tests assert exit 0 and no non-empty `additionalContext`.

### (b) `bd setup codex` and `bd setup gemini`

`bd setup codex` (project mode, run in a git repo) exits 0 and writes `.agents/skills/beads/SKILL.md`,
`.agents/skills/beads/agents/openai.yaml`, `AGENTS.md` (block between `BEGIN BEADS CODEX SETUP` and
`END BEADS CODEX SETUP`), `.codex/config.toml` (`[features]` / `hooks = true`), and `.codex/hooks.json`:

```json
{
  "hooks": {
    "PostCompact": [{"hooks": [{"command": "bd codex-hook PostCompact", "statusMessage": "Scheduling Beads context refresh", "type": "command"}], "matcher": "manual|auto"}],
    "PreCompact": [{"hooks": [{"command": "bd codex-hook PreCompact", "statusMessage": "Checking Beads context", "type": "command"}], "matcher": "manual|auto"}],
    "SessionStart": [{"hooks": [{"command": "bd codex-hook SessionStart", "statusMessage": "Loading Beads context", "type": "command"}], "matcher": "startup|resume|clear"}],
    "UserPromptSubmit": [{"hooks": [{"command": "bd codex-hook UserPromptSubmit", "statusMessage": "Refreshing Beads context", "type": "command"}]}]
  }
}
```

(Shown compacted; the file is pretty-printed.) `bd setup codex --global`, run only with sandboxed `HOME` and
`CODEX_HOME`, writes the same `hooks.json`, `config.toml`, and `AGENTS.md` to `$CODEX_HOME/`, and the skill to
`$HOME/.agents/skills/beads/`.

`bd setup gemini --project` writes `./GEMINI.md` and `./.gemini/settings.json`. `bd setup gemini` with no flag writes
`./GEMINI.md` but puts settings at `$HOME/.gemini/settings.json`. Both settings files hold:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [{"command": "bd prime --hook-json", "type": "command"}],
        "matcher": ""
      }
    ]
  }
}
```

Antigravity hook protocol (https://antigravity.google/docs/hooks.md): global file `~/.gemini/config/hooks.json`, shape
`{"<name>": {"SessionStart": [{"type": "command", "command": ...}]}}`, matcher ignored. SessionStart stdout is
`{"injectSteps":[{"systemMessage":{"systemMessage":"..."}}]}`, not the Claude `hookSpecificOutput` envelope, so
`tools/beads/bin/beads-antigravity-prime` converts `bd prime --hook-json` output. The Gemini CLI shape above does not
apply to Antigravity.

`bd setup --help` lists `--global` for claude, codex, cursor, and mux only; gemini takes `--project`.

### (c) Memories

`bd remember` accepts a key. Commands, run in a repo from `bd init --stealth --skip-hooks --skip-agents`:

| Step | Command | Output (exit) |
| -- | -- | -- |
| Store | `bd remember "use tabs in Makefile" --key makefile-tabs` | `Remembered [makefile-tabs]: use tabs in Makefile` (0) |
| List | `bd memories` | `Memories (1):`, then key and value (0) |
| Read by key | `bd recall makefile-tabs` | `use tabs in Makefile` (0) |
| Read by key, JSON | `bd recall makefile-tabs --json` | `{"found": true, "key": ..., "schema_version": 1, "value": ...}` (0) |
| Delete by key | `bd forget makefile-tabs` | `Forgot [makefile-tabs]: use tabs in Makefile` (0) |
| Read after delete | `bd recall makefile-tabs` | `No memory with key "makefile-tabs"` (1) |

Without `--key` the key is generated from the content. `bd remember <existing-key>` also reads (alias of recall).
`bd memories <word>` searches.

### (d) Database discovery

`bd` walks up from the cwd. From `<repo>/a/b/c`, `bd memories` returns the repo's memories and `bd where` prints
`<repo>/.beads`. From a sibling directory outside the repo, `bd memories` exits 1 with `Error: no beads database found`
and `bd where` exits 1 with `No active beads workspace found.`. `bd -C <repo> memories` works from anywhere.

## bd-guard limits

`bd-guard` is best-effort on inline command text. It misses `--body-file` writes, global flags that take a value before
the subcommand (`bd --db <path> create ...`), and quoted subcommands (`bd "remember" ...`). `make beads-push` (export,
gitleaks, and a home-path scan) is the backstop.

## beads-push

`make beads-push` is the only sanctioned way to sync the private beads store. It exports every record with
`bd export --all` to a temp file, scans it with `gitleaks dir --redact --no-banner`, and greps it for `/Users/<name>`
and `/home/<name>` paths. Only when all three pass does it run `bd dolt push --remote private`. Any failure exits 1 with
`beads-push: refused: <reason>`, and the temp export is always removed. Gitleaks output is discarded, so a finding never
prints the secret.
