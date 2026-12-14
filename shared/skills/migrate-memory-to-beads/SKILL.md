---
name: migrate-memory-to-beads
description: Use when the user asks to move this repository's native Claude memory into its own beads store.
disable-model-invocation: true
---

# migrate-memory-to-beads

Moves the native Claude memory of the current repo into that repo's beads store. The scripts do the mechanics; you
classify. `<skill dir>` is this skill's directory. `<scratch>` is the session scratch or temp directory. Never put
scratch files in the repo. Run every command from the repo root.

## Steps

1. Check that `bd`, `beads-init` and `beads-prime` are on `PATH`. If one is missing, stop and say beads is not set up on
   this machine.

2. Prepare the store.

   - No `.beads/`: ask the user to pick a tier, then run `beads-init --stealth` or `beads-init --shared`. Suggest
     stealth: only this user sees it and git ignores it. Shared is committed for the whole team.
   - `.beads/` exists: run `beads-init --adopt`.

   Non-zero exit: stop and show its message.

3. Run `python3 <skill dir>/scripts/discover.py`. It prints a JSON list of `{id, source_path, metadata, text}`. Non-zero
   exit: stop and report the message. Empty list: say there is nothing to migrate and stop.

4. Classify every entry. Read the user-level `AGENTS.md` or `CLAUDE.md` and this repo's own. Pick the first matching
   row:

   | Category | Condition | Decision |
   | -- | -- | -- |
   | `agents-md-collision` | Contradicts or duplicates an `AGENTS.md` rule | `ask-agents-md` |
   | `stale` | Obsolete or wrong | `drop` |
   | `cross-repo-preference` | Applies beyond this repo | `ask-agents-md` |
   | `personal` | Only useful to this user | `remember` in a stealth store, `keep` in a shared one |
   | `project-fact` | Useful to anyone working here | `remember` |

   The store is stealth if `git check-ignore -q --no-index .beads/config.yaml` exits 0, otherwise shared. `remember`
   needs a `key` and a `text`. Use a key only if `bd recall <key> --json` prints `"found": false`.

5. Review with the user. Write nothing to the store and delete nothing until this step is done.

   1. Resolve every `ask-agents-md`. If the user wants the rule in an `AGENTS.md`, edit that file only after the user
      says so, then set the entry to `drop`. If the user wants a beads memory and the store is stealth, set `remember`.
      Otherwise set `keep`.
   2. Rewrite every `remember` text: repo-relative paths instead of home paths, secrets named by reference (for example
      "the token in the keychain item X"), never the value.
   3. Send one message that shows every `drop` entry with its text and every `remember` into a shared store with its
      text, asks for an explicit yes for each, and says that a kept entry stays on disk but Claude no longer loads it in
      this repo. End your turn there. Only a reply to that message counts as a yes; an earlier one does not. An entry
      without a yes becomes `keep`. If there is no such entry, go on without asking.

6. Write `<scratch>/decisions.json` with one entry per discovered id. `decision` is `remember`, `drop` or `keep`:

   ```json
   {"entries": [
     {"id": "<id>", "category": "project-fact", "decision": "remember", "key": "<key>", "text": "<text>"},
     {"id": "<id>", "category": "stale", "decision": "drop"}
   ]}
   ```

   Then run `python3 <skill dir>/scripts/apply.py <scratch>/decisions.json`. It prints
   `{applied, skipped, kept, errors}` and deletes the native file of each applied entry. Exit 1 means one of:

   | Output | Meaning | Action |
   | -- | -- | -- |
   | Validation messages on stderr | Nothing written | Fix `decisions.json`, rerun |
   | Entries in `errors` | Partial write | Key already holds other text: pick a new key and rerun. Anything else: report it and stop |

   A rerun is safe: entries already applied come back as `skipped`. Report every other `skipped` id to the user; it is a
   mistyped id.

7. Verify. Run `beads-prime prime --hook-json` and check that every migrated key appears in `additionalContext`. If that
   text is over 10,000 characters, tell the user that Claude sees only a preview of it at session start.

8. Tell the user how the store syncs. If this repo's `AGENTS.md` says how, follow that. Otherwise a stealth store stays
   on this machine, and a shared one needs `bd dolt push`, which the user runs.
