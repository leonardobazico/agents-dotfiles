# usage

`usage-log` counts skill uses, agent sessions, and global `AGENTS.md` rule checks on this machine, as private evidence
for the monthly review in `docs/adr/ADR-001-keep-skills-and-rules-relevant.md`. Agent hooks pipe their raw payload to it
on stdin. It appends one line per event to a local log and never leaves the machine.

## Ownership

Owned by `tools/usage`:

| File | Stowed to |
| -- | -- |
| `bin/usage-log` | `~/.local/bin/usage-log` |
| `opencode/plugins/usage-log.js` | `~/.config/opencode/plugins/usage-log.js` |
| `antigravity-plugin/` | Copied to `~/.gemini/config/plugins/agents-dotfiles-usage/` by `agy plugin install` |
| `setup-usage.sh` | Repository only |
| `agents-md-rules.tsv` | Repository only |

`make setup-usage` sets up a machine in one step. It runs `setup-usage.sh`, which installs the Antigravity plugin with
`agy plugin install <absolute path>` when `agy` is on `PATH` and prints a skip line otherwise, then links
`bin/usage-log` and the OpenCode plugin through `make link-tools TOOLS=usage`. Every hook exits 0 without logging until
`usage-log` is linked. `agy plugin install` copies the folder, so rerun `make setup-usage` after changing it. It stays
out of `link-all`, like the other setup targets. The plugin is a native Antigravity plugin with `hooks.json` at its
root, because `tools/beads` owns `~/.gemini/config/hooks.json`.

Named here, owned elsewhere:

- `SessionStart` (matcher `startup|clear`), `UserPromptSubmit`, and `PostToolUse` (matcher `Skill|Read`) entries in
  `harnesses/claude/settings.json`. Each is guarded so a machine without `~/.local/bin/usage-log` exits 0.
- `SessionStart` (matcher `startup|clear`), `UserPromptSubmit`, and `PostToolUse` (matcher `Bash`) groups in
  `harnesses/codex/hooks.json`, guarded the same way. Each is the last group of its event: Codex keys a hook's approval
  by its group and hook index (the `[hooks.state]` keys in `~/.codex/config.toml`), so appending leaves the approvals of
  the hooks before it in place.
- `AGENTS_DOTFILES_USAGE_OFF=1` in the child environment of `scripts/run_claude_evals.py` and
  `scripts/codex_evals/codex_agent.py`, so eval sessions are not counted.
- `TOOLS`, `TOOL_TARGETS_usage`, `TARGET_usage_bin`, `TARGET_usage_opencode`, and the `setup-usage`, `usage-summary`,
  and `usage-review-next` targets in the `Makefile`.

## State

Everything lives in `${XDG_STATE_HOME:-$HOME/.local/state}/agents-dotfiles/`, outside the repo so a fresh clone cannot
reset it. The directory is kept at mode `0700` and every file at `0600`, whatever the umask.

| File | Holds |
| -- | -- |
| `machine-id` | A random UUID, created by `usage-log` on its first logged event |
| `usage.tsv` | The event log |
| `session-tokens.json` | SHA-256 of `<agent>:<session id>` mapped to a random token and its last-seen date |
| `pending-prompt.json` | SHA-256 of the session id mapped to the skill names its latest prompt named, for the 32 most recent sessions |
| `last-prompt.json` | Antigravity only: SHA-256 of the session id mapped to a SHA-256 of its latest prompt, for the 32 most recent sessions |
| `last-summary` | The last day `make usage-summary` recorded, as `YYYY-MM-DD` |

A damaged `.json` file reads as empty and is replaced on its next write, so it costs at most the session tokens and
pending prompts it held rather than stopping every hook.

`usage.tsv` has seven tab-separated fields and nothing else:

| Field | Values |
| -- | -- |
| date | `YYYY-MM-DD`, local time |
| machine | The UUID from `machine-id` |
| agent | `claude`, `codex`, `agy`, or `opencode`; empty for `rule-check` |
| session | 16 hex characters, never the agent's session id; empty for `rule-check` |
| kind | `session`, `skill`, or `rule-check` |
| name | The skill name or rule ID; empty for `session` |
| invoked_by | `user`, `model`, or `subagent`; empty for `session` and `rule-check` |

## Behavior

- A skill name is logged only when it is on the allowlist built from what is installed: `pstack:<folder>` and
  `superpowers:<folder>` from `~/.claude/plugins/cache/*/<plugin>/*/skills/`,
  `~/.codex/plugins/cache/*/<plugin>/*/skills/`, `~/.gemini/config/plugins/<plugin>/skills/`, and
  `~/.cache/opencode/npm/git-<plugin>-*/*/node_modules/<plugin>/skills/`; `pstack:<name>` for each name in
  `~/.config/opencode/pstack/installed-skills.txt` whose folder is in `~/.config/opencode/skills/`; and bare folder
  names from this repo's `shared/skills/` (except `templates`). The repo is found from the real path of `bin/usage-log`.
  Anything else is dropped.
- Claude Code: `SessionStart` logs one `session` line. Its matcher leaves out `resume`, which keeps the original session
  id (`claude --help`, `--fork-session`), and `compact`, which continues the session. A `Skill` tool call logs `model`,
  or `subagent` when the payload carries `agent_id`. A `Read` of a `SKILL.md` counts the same way, but only when the
  file resolves into a `pstack` or `superpowers` skills folder of the plugin cache or into this repo's `shared/skills/`;
  a `SKILL.md` anywhere else is dropped.
- Claude Code: `UserPromptSubmit` logs `user` for each allowlisted `/<plugin>:<skill>`, `$<plugin>:<skill>`, or bare
  `/<skill>` standing as its own token anywhere in the prompt, because slash expansion loads the skill without a tool
  event. Bare names come only from this repo's `shared/skills/`, so `/help` or a path such as `/usr/bin` is dropped.
- Codex: `SessionStart` logs one `session` line, with the same matcher as Claude Code. Codex has no skill tool; the
  model loads a skill by reading its `SKILL.md` through the shell. A `Bash` call logs `model` once for each distinct
  skill whose `SKILL.md` appears as a word in a simple command that prints a file and resolves into a skills folder
  above; relative words resolve against the payload's `cwd`, and `~/` and `$HOME` against `HOME`. A simple command is
  one piece of the command line split at `|`, `&`, `;`, and newlines, and it prints a file when its first word is `cat`,
  `sed`, `head`, `tail`, `nl`, `less`, `bat`, or `awk` (by base name), or it starts with `rtk read`, the form RTK
  rewrites `cat` and `head` into. `grep`, `ls`, `find`, and other searches name a `SKILL.md` without loading it, so they
  do not count. The captured Codex payloads carry no subagent marker, so nothing logs `subagent`.
- Codex: `UserPromptSubmit` logs `user` for each allowlisted `$<plugin>:<skill>` or bare `$<skill>`, because a `$`
  mention injects the skill into the turn without a tool event. Bare `/<skill>` is a Codex slash command, not a skill,
  and is not matched.
- Antigravity: payloads are camelCase. A subagent runs as its own conversation whose `conversationId` differs from the
  `rootConversationId` it shares with its parent, so the session id is `rootConversationId` and anything from a
  conversation that is not its own root comes from a subagent. `SessionStart` logs one `session` line for a root
  conversation only, because a subagent fires `SessionStart` too. A `PostToolUse` of `read_file` whose
  `toolCall.args.Path` resolves into a skills folder above logs `model`, or `subagent` inside a subagent; the stowed
  `~/.gemini/config/skills/<skill>` links resolve into this repo's `shared/skills/`.
- Antigravity: slash expansion loads a skill without a `read_file`, so `PreInvocation` with `invocationNum` 0 in a root
  conversation logs `user` for each allowlisted `/<skill>`, `/<plugin>:<skill>`, or `$<plugin>:<skill>` standing as its
  own token in `lastUserInput`. A bare `/<skill>` resolves to this repo's skill of that name, else to the one `pstack`
  or `superpowers` skill of that folder name; a name both plugins carry is dropped. Later invocations of the turn are
  skipped. When a subagent's message wakes the parent, Antigravity starts a new turn at `invocationNum` 0 with the same
  `lastUserInput`, so a prompt equal to the session's previous one is not counted again; a user who sends the same
  prompt twice in a row is counted once.
- Antigravity: every hook prints `{}` and exits 0, whatever happens, because Antigravity parses hook stdout as JSON. The
  plugin's commands guard a missing `~/.local/bin/usage-log` the same way. They run synchronously on every model call
  and every `read_file`; each costs about 50 ms (about 60 ms with macOS's `/usr/bin/python3`, which the desktop app
  finds first because its `PATH` lacks Homebrew), mostly Python start-up.
- OpenCode: the plugin in `opencode/plugins/` uses the V2 plugin API (`setup(ctx)`), which OpenCode 2.5.1 loads from
  `~/.config/opencode/plugins/`, the folder `rtk.ts` already uses. It has no V1 `server()` entry point: the repo's
  `opencode.json` already needs V2. For each call it starts `~/.local/bin/usage-log opencode` detached, writes one JSON
  object to its stdin, and does not wait. A missing binary is skipped, and every error is swallowed. The payload is
  `{"event", "tool", "args", "sessionID", "parentID", "directory"}`. `args` is the tool's input. `parentID` is the root
  session of a subagent and is left out otherwise. `directory` is the plugin's `ctx.location.directory`.
- OpenCode: `opencode run` delivered no `session.created` for its own session, only for the subagent's, likely because
  creating the session is what loads the plugin. So the plugin sends `session.execution.started` once per session id per
  plugin process instead. A session that runs after OpenCode restarts counts again. `session.created` carries `parentID`
  for a subagent session, and the plugin maps each subagent session to its root. A start with a `parentID` is not a
  session.
- OpenCode: `tool.execute.after` (V2 `ctx.tool.hook("execute.after")`) with status `completed` logs `model`, or
  `subagent` with a `parentID`. Failed calls are dropped. For the `skill` tool, `args.id` resolves to `pstack:<id>` when
  the listing names it, else to a bare repo skill, else to `superpowers:<id>`; anything else is dropped. A `read` whose
  `args.path` resolves into a skills folder above counts too; relative paths resolve against `directory`. The session id
  is `parentID`, else `sessionID`, so a subagent shares its root's token. OpenCode has no prompt hook here.
- One load seen by two hooks counts once: the prompt's names are kept per session, and the first `Skill`, `Read`, or
  shell load of one of them by the main agent is not logged again. A new prompt replaces the session's names. Later
  loads, other skills, and subagent loads count separately.
- `tests/fixtures/claude/` holds payloads captured from Claude Code on 2026-12-20 with private values replaced. The
  subagent fixture adds `agent_id` and `agent_type` to the captured `PostToolUse` shape, as Claude Code sends inside a
  subagent. The foreign `SKILL.md` read fixture swaps the captured path for one outside every skills folder.
- `tests/fixtures/codex/` holds payloads captured from `codex exec` 0.178.0 on 2026-12-20, with hooks passed inline as
  `-c hooks.<Event>=[...]` and `--dangerously-bypass-hook-trust`, so no live config changed. Private values are
  replaced, the prompt is shortened, and the shell output is cut to the frontmatter.
- `tests/fixtures/agy/` holds payloads captured from `agy -p` 1.5.32 on 2026-12-20 through a capture plugin in a scratch
  workspace's `.agents/plugins/`, so no live config changed. Private values and ids are replaced and the tool results
  are cut. The woken-turn fixture's `lastUserInput` is shortened.
- `tests/fixtures/opencode/` holds what the plugin sent from `opencode run --standalone` 2.5.1 on 2026-12-20, and
  `plugin_events.json` the V2 events and tool results it received. A local OpenAI-compatible stub served scripted tool
  calls, so no provider account was needed, and `HOME` and the XDG directories were temporary, so no live config
  changed. Ids and paths are replaced and tool results cut. `tests/opencode_plugin_driver.mjs` replays those events into
  the plugin under `node`, as the plugin host.
- Every Claude Code usage hook runs with `async: true`: they add no context, so a session never waits on them. The
  prompt hook finishes long before the model's first tool call, so deduplication does not depend on the order. Codex
  usage hooks run synchronously, before the turn goes on; each call costs about 50 ms, mostly Python start-up.
- `AGENTS_DOTFILES_USAGE_OFF` set to any non-empty value turns logging off.
- In a hook mode (`claude`, `codex`, `agy`, `opencode`), any error exits 0 with no output (`{}` for Antigravity) and no
  log line, even when `usage_log` cannot be imported. A broken logger shows up as missing `session` lines, not as a
  blocked session. `summary` and `rule-check` are run by a human or a check, so an import failure prints its traceback
  and exits non-zero; `tests/broken_install_test.py` holds `bin/usage-log`'s hook replies to `usage_log.agents`.

## Rule table

`agents-md-rules.tsv` gives each bullet of the global `shared/agents-md/AGENTS.md` a stable ID. Its columns are `id`,
`quote`, `enforcer`, and `reports-firing`. `quote` is a verbatim piece of the bullet; `tests/rules_table_test.py` fails,
naming the row or the bullet, when a quote no longer matches exactly one bullet or a bullet has no row. A bullet is a
line starting with `- ` or `1. ` outside fenced code, joined with its indented continuation lines. `enforcer` names the
check that enforces the rule, or `prose-only`. `reports-firing` is `yes` once that check calls the logger; no check does
yet. The table lives here rather than in `shared/agents-md/`, which is stowed into every agent's config.

A check reports that it fired with `usage-log rule-check <rule-id>`. It logs one `rule-check` line with empty agent and
session, because a check is not an agent session. An ID not in the table, a missing ID, or extra arguments log nothing.
It prints nothing and exits 0.

## Summary

`make usage-summary` runs `usage-log summary` on one machine. Its window runs from the day after `last-summary`, or from
the first logged day, to yesterday; today is left out because it is still being logged. It prints a markdown summary of
the window:

- Sessions per agent. An agent with no `session` line reads `not measured`, never 0.
- Below the sessions table, one note per agent whose payload cannot tell a subagent's start from a session's, saying its
  count includes subagents. Only Codex: its captured payloads carry no subagent marker. Claude Code fires no
  `SessionStart` for a subagent, and Antigravity and OpenCode name the root of a subagent.
- Per agent, skill, and invoked-by: uses, and sessions with any use, counted by distinct session token. An empty
  invoked-by reads `unknown`. For each agent with a `session` line in the window, every skill in this machine's
  allowlist (the skills folders above) with no use reads `none` and 0, so a skill that never fired still has a row to
  judge. An agent without sessions gets no such rows, so it still reads `not measured`.
- Per rule in `agents-md-rules.tsv`: its enforcer and check count, or `not wired` when `reports-firing` is `no`.

The heading names the machine by its label from the beads memory `machine-labels`, a JSON object mapping machine UUID to
label (`bd remember --key machine-labels '{"<uuid>": "a"}'`); an unmapped UUID shows as itself. The summary holds only
agent names, skill names, rule IDs, enforcers, dates, and counts.

`make usage-current` prints the same summary from the day after `last-summary` through today, and stops there: no
confirmation, no beads write, no trim, no push. Use it to watch usage as it happens or to check that hooks are logging.
It reads `nothing logged yet` on a machine where no hook has logged.

`make usage-summary` then asks for confirmation. Only `y` or `yes` goes on; anything else writes nothing. On
confirmation it creates a beads `chore` labeled `usage-summary` with the summary as its description, trims the log to
events after the window, drops `session-tokens.json` entries last seen in the window, writes `last-summary`, and runs
`make beads-push`. The log is trimmed before the push, so a failed push is retried with `make beads-push` alone; a rerun
of `make usage-summary` starts after the recorded window instead of recording it twice. `usage-log` appends and trims
under one lock on the state directory, so a hook that fires during the trim is not lost.

## Review

`make usage-review-next` runs `usage-log review-next`. It creates a beads `task` labeled `usage-review`, titled
`Monthly skill and rule review <YYYY-MM>` for the month it falls due, with the review steps as its description, and
defers it with `bd defer --until` to one calendar month after today (the last day of a shorter month: 2026-01-31 ->
2026-02-28). Then it closes every review that was still open before it ran. Creating first means a failed `bd create`
leaves the current review open, and a rerun ends with the same single open review. It writes only to the local store;
the next `make usage-summary` or `make beads-push` syncs it.

Run it once after machine a passes its per-machine check to create the first review, and at the end of each review to
chain the next.

## Per-machine check

Run on each machine before its counting window starts, after `make setup-usage` and `make relink-harnesses`. Watch the
log with `tail -f "${XDG_STATE_HOME:-$HOME/.local/state}/agents-dotfiles/usage.tsv"`.

Claude Code:

1. Start a new session. Expect one `session` line.
2. Ask for a task the model answers by loading a skill. Expect one `skill` line with `model`.
3. Type `/pstack:<skill> <task>`. Expect one `skill` line with `user`, and none for the load that follows.
4. Ask for a task where one skill loads another. Expect one `skill` line per skill loaded.
5. Ask for a subagent that loads a skill. Expect one `skill` line with `subagent`.
6. Run `/compact`. Expect no new `session` line.
7. Confirm no line holds a path, prompt text, or the session id.

Codex:

1. Run `/hooks` and approve the three `usage-log` hooks. Every edit to `harnesses/codex/hooks.json` needs this again; an
   unapproved hook never runs.
2. Start a new session. Expect one `session` line.
3. Ask for a task the model answers by loading a skill. Expect one `skill` line with `model`.
4. Type `$pstack:<skill> <task>`. Expect one `skill` line with `user`, and none if the model then reads that `SKILL.md`.
5. Type `$<repo-skill> <task>` for a skill from `shared/skills/`. Expect one `skill` line with `user`.
6. Ask for a task where one skill loads another. Expect one `skill` line per skill loaded.
7. Resume the session with `codex resume`. Expect no new `session` line.
8. Ask for a subagent that reads a skill. Record whether a second `session` line appears; the summary assumes it does.
9. Confirm no line holds a path, prompt text, or the session id.

OpenCode, after `make setup-usage`:

1. Start a new session in the TUI and send a prompt. Expect one `session` line.
2. Ask for a task the model answers by loading a skill. Expect one `skill` line with `model`.
3. Ask for a subagent that loads a skill. Expect one `skill` line with `subagent` and no second `session` line.
4. Ask for a skill from `shared/skills/` and one from superpowers. Expect the bare and `superpowers:` names.
5. Type `/<pstack-skill>` as a command. Record whether a line appears; slash loading was not checked.
6. Confirm no line holds a path, prompt text, or the session id.

Antigravity, after `make setup-usage`:

1. Run `agy plugin list`. Expect `agents-dotfiles-usage` enabled with one hook.
2. Start a new session. Expect one `session` line.
3. Ask for a task the model answers by reading a skill. Expect one `skill` line with `model`.
4. Type `/<skill> <task>` for a `pstack` skill. Expect one `skill` line with `user`, and none if the model then reads
   that `SKILL.md`.
5. Ask for a subagent that reads a skill. Expect one `skill` line with `subagent` and no second `session` or `user`
   line.
6. Start one session from the Antigravity desktop app, not a terminal. Expect one `session` line. The app's `PATH` lacks
   Homebrew and mise, so the hook runs under macOS's `/usr/bin/python3` (3.9); a terminal check cannot show this.
7. Resume a conversation. Record whether a `session` line appears; the hooks were not checked on resume.
8. Confirm no line holds a path, prompt text, or the conversation id.
