## Beads Rules

This repository uses beads (`bd`) as its memory store. These rules win over the beads text below.

- Track multi-step work with `bd ready`, `bd update <id> --claim`, `bd close <id>`. No markdown TODO lists.
- Store durable project facts with `bd remember`. In a shared store, only facts useful to any collaborator; no personal
  preferences.
- Beads never overrides an `AGENTS.md`. If a memory would contradict or duplicate an `AGENTS.md` rule, ask the user
  whether to update `AGENTS.md` instead of storing it.
- Never change a beads remote unless the user asks.
- Never write secrets, tokens, env values, absolute paths, usernames, or hostnames into issues, comments, or memories.
