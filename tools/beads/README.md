# beads

## Verified behavior

Probed on 2026-12-13 with `bd version 1.3.4 (Homebrew)`. Every probe ran with `HOME`, `CODEX_HOME`, and
`XDG_CONFIG_HOME` pointed at fresh temp directories.

### (a) `bd prime --hook-json` outside a beads repo

| Command | Where | Exit | Stdout |
| -- | -- | -- | -- |
| `bd prime --hook-json` | `$HOME` and a git repo without `.beads/` | 0 | `{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":""}}` |
| `echo '{}' \| bd codex-hook SessionStart` | `$HOME` and a git repo without `.beads/` | 0 | nothing (0 bytes stdout and stderr) |

Outside a beads project `bd prime --hook-json` exits 0 with an empty-context SessionStart envelope, which adds no
context. Hook contract tests assert exit 0 and no non-empty `additionalContext`.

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
`tools/beads/bin/beads-antigravity-prime` converts the output of `beads-prime prime --hook-json`. The Gemini CLI shape
above does not apply to Antigravity.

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

## Opting a repo in

A repo has no beads unless you opt it in. `beads-init` is the one supported way. Run it anywhere inside the repo's main
checkout; it always acts on the repo root.

| Command | Use it when | It changes |
| -- | -- | -- |
| (none) | The default. Agents use their native memory | Nothing |
| `beads-init --stealth` | You want beads here, and teammates must not see it | Creates `.beads/`, which git ignores |
| `beads-init --shared` | The whole team wants the store in git | Creates `.beads/` and lets bd commit it with `.gitignore`, as `bd init: initialize beads issue tracking` |
| `beads-init --adopt` | The repo already has `.beads/`, or you cloned a shared one | Runs `bd bootstrap --yes` when the clone has no database yet |

Every tier also sets `"autoMemoryEnabled": false` in the repo's `.claude/settings.local.json`, which turns Claude Code's
native memory off for that repo alone, and adds the file to `.git/info/exclude` if git does not ignore it yet. One run
in the main checkout covers every linked worktree (checked on Claude Code 2.1.352).

- Issue ids start with the directory name. Pass `--prefix <name>` when that is not a valid prefix, for example when it
  has a space.
- `--shared` needs a clean working tree. It writes no `AGENTS.md`, `CLAUDE.md` or harness files; a teammate who wants
  them runs `bd setup`.
- Teammates get a shared store's issues only after `bd dolt push`. Until then `--adopt` refuses in their clone instead
  of creating an empty store. If an agent session already left an empty database there, `--adopt` moves it to a temp
  directory and prints where.
- A refusal exits 1, names the fix, and changes nothing. A failed `bd init` removes what it created.
- A bare repo that has only linked worktrees is not supported, because it has no main checkout.

## bd-guard limits

`bd-guard` is best-effort on inline command text. It misses `--body-file` writes, global flags that take a value before
the subcommand (`bd --db <path> create ...`), quoted subcommands (`bd "remember" ...`), and a write split with a
backslash-newline line continuation. `make beads-push` (export, gitleaks, and a home-path scan) is the backstop.

### Direct pushes

`bd-guard` blocks `bd dolt push`, `bd sync` and `bd federation sync` in Claude Code and Codex, in every repo, because
they push without the scans in `make beads-push`. In a shared-store repo the user runs the push. It does not cover a
push inside a script file, a shell variable, `eval`, text piped to a shell, or a command substitution within double
quotes or a heredoc.

OpenCode denies only the plain `bd dolt push` and `bd sync` in `harnesses/opencode/opencode.json`; a leading assignment,
launcher, path or global flag gets past it. Antigravity blocks none of them.

### Issue ids in stealth repos

In a repo whose `.beads/` git ignores, `bd-guard` also blocks a real beads issue id in text teammates can see. It checks
`git commit|tag|merge` and `gh pr|issue|release create|edit|comment|review|merge|close`, in every repo the command
targets: the hook's directory, each `cd` or `pushd`, and `git -C`. It asks `bd show` whether the id exists, so with the
prefix `api` a word like `api-client` passes. The word "beads", ids inside `bd` commands, shared repos and repos without
beads all pass.

It does not cover:

- OpenCode, Antigravity, GitHub MCP tools and `gh api`
- `git commit -F`, `gh --body-file`, and messages written in an editor
- a directory held in a shell variable
- a custom id with more than one hyphen after the prefix, such as `api-login-fix`
- branch names

A `commit-msg` git hook would cover more, but it would clash with the hooks of the team's own repo.

## beads-push

`make beads-push` is the only sanctioned way to sync the private beads store. It exports every record with
`bd export --all` to a temp file, scans it with `gitleaks dir --redact --no-banner`, and greps it for `/Users/<name>`
and `/home/<name>` paths. Only when all three pass does it run `bd dolt push --remote private --no-adopt`. Any failure
exits 1 with `beads-push: refused: <reason>`, and the temp export is always removed. Gitleaks output is discarded, so a
finding never prints the secret.

## Ownership

Owned by `tools/beads`:

| File | Stowed to |
| -- | -- |
| `antigravity/hooks.json` | `~/.gemini/config/hooks.json` |
| `bin/beads-init` | `~/.local/bin/beads-init` |
| `bin/bd-guard` | `~/.local/bin/bd-guard` |
| `bin/beads-antigravity-prime` | `~/.local/bin/beads-antigravity-prime` |
| `bin/beads-prime` | `~/.local/bin/beads-prime` |
| `beads-rules.md` | Not stowed; `beads-prime` reads it here |

`tools/beads` owns the whole `~/.gemini/config/hooks.json`. Existing global Antigravity hooks are moved to
`hooks.json.bak` by `setup-beads` and restored by `teardown-beads`.

Named here, owned elsewhere:

- `SessionStart` and `PreToolUse` guard entries in `harnesses/claude/settings.json`.
- `SessionStart` and guard entries in `harnesses/codex/hooks.json` (moved there from `tools/rtk`).
- `opencode-beads@0.9.0` in `harnesses/opencode/opencode.json` and `plugins/manifest.tsv`.

The session hooks call bd through `beads-prime`, which puts `beads-rules.md` before bd's text. The rules live there and
not in the global `AGENTS.md`, so only repos with beads get them. They come first because Claude Code replaces hook
context over 10,000 characters with a preview of the first 2,000, and about 30 memories reach that. Outside a beads
repo, or without `bd`, `beads-prime` prints nothing. Codex runs it on `SessionStart` and on `UserPromptSubmit`, where bd
restores its context after a compaction. Antigravity goes through `beads-antigravity-prime`, because its hook protocol
is `injectSteps`, not the Claude envelope.

Known limit: OpenCode loads bd's text through `opencode-beads`, without `beads-rules.md`.

## Why no `bd setup --global`

`bd setup <recipe> --global` writes to `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md`. Both are stow symlinks into
`shared/agents-md/AGENTS.md`, so the write would land in this repo's tracked file. `setup-beads.sh` never runs it. The
hooks are declared in the harness config files instead.

## Setup and manual steps

`make setup-beads` installs or upgrades `bd` and links the tool packages. A machine that pulls a change to the hook
commands gets no beads context until it reruns `make setup-beads`, because the hooks call `beads-prime`, which must be
linked first. Then, per harness:

| Harness | Step |
| -- | -- |
| Codex | Open `/hooks` and approve the changed hook hash |
| Antigravity | Settings > Customizations > Hooks: confirm the beads hook is listed |
| OpenCode | Restart so `opencode-beads` loads |

A GUI-launched Antigravity may lack `~/.local/bin` or `/opt/homebrew/bin` on `PATH`. Then its hook is silent. Check with
`command -v bd beads-antigravity-prime` in the environment the app was launched from, or run `beads-antigravity-prime`
in a project with `.beads/`; empty output means the hook cannot work.

## Private store for this repo

Init is pending the choice of private remote. This repo's store must never use `origin`: `bd dolt push` would publish
every issue and memory to `refs/dolt/data` on the public repo. Sync only with `make beads-push`.

```bash
cd ~/agents-dotfiles
bd init --stealth --skip-hooks --skip-agents
bd dolt remote list
bd dolt remote remove origin
bd dolt remote add private <private remote URL>
make beads-push
```

`--stealth` keeps beads files out of commits, `--skip-hooks` leaves `.git/hooks` to `pre-commit`, `--skip-agents` keeps
the hand-maintained `AGENTS.md`. The issue prefix defaults to the directory name, `agents-dotfiles`.

A new empty GitHub repo needs one initial commit on `main` before the first push: Dolt cannot push to a git remote with
no branch.

Second machine: run `make beads-join` after `make setup-beads`. It asks for the private remote's git URL (or reads
`BEADS_PRIVATE_REMOTE`), so the address stays out of this public repo, then runs
`bd init --stealth --skip-hooks --skip-agents`, adds the remote as `private`, pulls, and ends with `beads-init --adopt`.
It refuses when `.beads/` already exists.

A machine that ran `setup-rtk` before the rtk Codex hooks moved to `harnesses/codex` needs the fix in
`tools/rtk/README.md` under "Upgrading a machine linked before the move".

## Schema upgrades

One machine is the designated migrator. It runs `bd migrate schema` and then `make beads-push`. Other machines upgrade
the binary and run `bd bootstrap`. Upgrade guide: https://beads.gascity.com/getting-started/installation.md

## Isolation rules

1. Each project gets one `bd init`. No home-level database.
2. Leave `routing.mode` unset. Do not set `repos.additional`.
3. If you use contributor routing, point `routing.contributor` at a per-project repo, never the shared default
   `~/.beads-planning`.
4. Never export `BEADS_DIR` globally. Set it per project, for example in `.envrc`, only when needed.

Check with `bd repo list` (empty), `bd config get routing.mode` (unset or `explicit`), and `env | grep BEADS_DIR`
(empty).

## Teardown

`make teardown-beads` is partial by design.

| Surface | Teardown |
| -- | -- |
| `tools/beads` package links | Unlinked, `.bak` files restored |
| `memories` key an older setup wrote in `~/.codex/config.toml` | Restored from its record, then the record is deleted |
| `autoMemoryEnabled` in each repo's `.claude/settings.local.json` | Left in place. Delete the line to turn native memory back on there |
| Committed config: Claude and Codex hook entries, OpenCode plugin | Left in place; they apply to every machine and already pass through when the beads commands are missing. Backing them out is a revert commit |
| `bd` binary, every project's `.beads/` | Left alone |

## Native memory

Native agent memory is on by default. A repo that opts in turns it off for itself:

| Harness | In a repo with beads | Elsewhere |
| -- | -- | -- |
| Claude Code | Off, through the repo's `.claude/settings.local.json` (see Opting a repo in) | On, Claude Code's own default |
| Codex | Not managed per repo. Codex memories are off by default upstream | Same |
| Antigravity, OpenCode | No native memory setting found | Same |

Older versions of `make setup-beads` wrote `memories = false` under `[features]` in `~/.codex/config.toml` and recorded
the earlier value in `${XDG_STATE_HOME:-~/.local/state}/agents-dotfiles/beads-native-memory.json`. `make setup-beads`
and `make teardown-beads` both run `native_memory.py restore`, which puts that value back and deletes the record.
Without a record they change nothing. A config they cannot edit safely is left alone, with a message naming the key.

Turning native memory off leaves the files Claude already wrote in place. To move them into the repo's store, start
`/migrate-memory-to-beads` in that repo. It is optional and works on one repo at a time.

## Upgrading a machine set up before beads became opt-in

1. `git pull` in this repo.
2. `make setup-beads`, which links the new commands and restores the Codex key.
3. `beads-init --adopt` in the main checkout of each repo that has `.beads/`. Until then, Claude Code uses native memory
   and beads side by side there.
4. In Codex, open `/hooks` and approve the changed hooks.
