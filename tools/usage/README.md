# usage

`usage-log` counts skill uses and agent sessions on this machine, as private evidence for the monthly review in
`docs/adr/ADR-001-keep-skills-and-rules-relevant.md`. Agent hooks pipe their raw payload to it on stdin. It appends one
line per event to a local log and never leaves the machine.

## Ownership

Owned by `tools/usage`:

| File | Stowed to |
| -- | -- |
| `bin/usage-log` | `~/.local/bin/usage-log` |

`make link-tools TOOLS=usage` links it; `make link-tools` links every tool package.

Named here, owned elsewhere:

- `SessionStart` (matcher `startup|clear`) and `PostToolUse` (matcher `Skill`) entries in
  `harnesses/claude/settings.json`. Each is guarded so a machine without `~/.local/bin/usage-log` exits 0.
- `AGENTS_DOTFILES_USAGE_OFF=1` in the child environment of `scripts/run_claude_evals.py` and
  `scripts/codex_evals/codex_agent.py`, so eval sessions are not counted.
- `TOOLS`, `TOOL_TARGETS_usage`, and `TARGET_usage_bin` in the `Makefile`.

## State

Everything lives in `${XDG_STATE_HOME:-$HOME/.local/state}/agents-dotfiles/`, outside the repo so a fresh clone cannot
reset it. The directory is kept at mode `0700` and every file at `0600`, whatever the umask.

| File | Holds |
| -- | -- |
| `machine-id` | A random UUID, created by `usage-log` on its first logged event |
| `usage.tsv` | The event log |
| `session-tokens.json` | SHA-256 of `<agent>:<session id>` mapped to a random token and its last-seen date |

`usage.tsv` has seven tab-separated fields and nothing else:

| Field | Values |
| -- | -- |
| date | `YYYY-MM-DD`, local time |
| machine | The UUID from `machine-id` |
| agent | `claude` |
| session | 16 hex characters, never the agent's session id; empty for `rule-check` |
| kind | `session` or `skill` |
| name | The skill name; empty for `session` |
| invoked_by | `model` or `subagent`; empty for `session` |

## Behavior

- A skill name is logged only when it is on the allowlist built from what is installed: `pstack:<folder>` and
  `superpowers:<folder>` from `~/.claude/plugins/cache/*/<plugin>/*/skills/`, and bare folder names from this repo's
  `shared/skills/` (except `templates`). The repo is found from the real path of `bin/usage-log`. Anything else is
  dropped.
- Claude Code: `SessionStart` logs one `session` line. Its matcher leaves out `resume`, which keeps the original session
  id (`claude --help`, `--fork-session`), and `compact`, which continues the session. A `Skill` tool call logs `model`,
  or `subagent` when the payload carries `agent_id`.
- `tests/fixtures/claude/` holds payloads captured from Claude Code on 2026-12-20 with private values replaced. The
  subagent fixture adds `agent_id` and `agent_type` to the captured `PostToolUse` shape, as Claude Code sends inside a
  subagent.
- Both Claude Code hooks run with `async: true`: they add no context, so a session never waits on them.
- `AGENTS_DOTFILES_USAGE_OFF` set to any non-empty value turns logging off.
- Any error exits 0 with no output and no log line. A broken logger shows up as missing `session` lines, not as a
  blocked session.

## Per-machine check

Run on each machine before its counting window starts, after `make link-tools TOOLS=usage` and `make relink-harnesses`.
Watch the log with `tail -f "${XDG_STATE_HOME:-$HOME/.local/state}/agents-dotfiles/usage.tsv"`.

Claude Code:

1. Start a new session. Expect one `session` line.
2. Ask for a task the model answers by loading a skill. Expect one `skill` line with `model`.
3. Ask for a task where one skill loads another. Expect one `skill` line per skill loaded.
4. Ask for a subagent that loads a skill. Expect one `skill` line with `subagent`.
5. Run `/compact`. Expect no new `session` line.
6. Confirm no line holds a path, prompt text, or the session id.
