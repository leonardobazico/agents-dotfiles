# pstack in Antigravity

pstack skills use Cursor names. In Antigravity, read this file once per session, then map each Cursor name in a skill
with the tables below. `<pstack>` means the folder that holds `skills/` and `docs/`: `~/.gemini/config/plugins/pstack`.
If a Cursor field has no row, drop it and say so. Never pass a field or value the tool schema rejects.

## Tools

| Cursor | Antigravity |
| -- | -- |
| `Task` | `invoke_subagent`. `send_message` continues it; `manage_subagents` lists or stops it. |
| `AskQuestion` | `ask_question`. In `--print` mode it cannot reach the user, so ask in plain text. |
| Open a todolist, or copy steps into the todolist tool | `update_steps`. |
| Run another pstack skill (`/name` or "the **name** skill") | `read_file` on `<pstack>/skills/<name>/SKILL.md` and follow it. |
| `Grep`, `Glob` | `run_command` with `rg` or `rg --files`. |
| File edits | `edit_file`, or `write_file` for a new file. |
| `swarm` skill's parallel workers | `invoke_subagent` once per worker, or the `swarm` tool when the step needs a shared board. |

## Subagent fields

| Cursor | Antigravity |
| -- | -- |
| `subagent_type: generalPurpose` | A plain `invoke_subagent` call. |
| `poteto-agent` | Once per session, `define_subagent` a type named `poteto-agent` whose instructions say: "Read `<pstack>/skills/poteto-mode/SKILL.md` in full, including its Principles index, before any work." Give the absolute path. Then invoke that type. |
| `comment-sicko` | `invoke_subagent` whose brief asks it to read `<pstack>/skills/no-comments/SKILL.md` and delete every comment that skill would delete. |
| `readonly: true` | Say "do not edit files" in the brief, then check `git status` afterward. |
| `environment: "cloud"` | Tell the worker to run `git worktree add` on a new branch and work there. Name the branch or commit. |
| `environment: "local"`, `run_in_background` | Omit. Subagents already run in the background. |
| `cloud_base_branch: <b>` | Tell the worker to check out `<b>` first. |
| `resume` | `send_message` to the same subagent when it still runs; otherwise invoke a new one and paste the earlier result into its brief. |
| `file_attachments` | List the paths in the brief. |

## Models

| Cursor | Antigravity |
| -- | -- |
| Any model slug, `auto`, or `inherit-parent` | Omit the model so the subagent runs on the session model, and say so when the skill named a specific model. |
| The `pstack-models.mdc` rule | Antigravity has no rule file for it. Use the session model for every role. |

## setup-pstack

Do not write a model rule. Say that Antigravity runs every pstack role on the session model.

## Paths

| Cursor | Antigravity |
| -- | -- |
| `.cursor/skills/`, `~/.cursor/skills/` | `~/.gemini/config/skills/` |
| `~/.cursor/plugins/`, `.cursor-plugin/plugin.json` | `~/.gemini/config/plugins/`, `plugin.json` |
| `.cursor/rules/*.mdc`, always-applied rules | `AGENTS.md`. Antigravity never reads `.mdc` files. |
| `https://github.com/cursor/plugins/blob/main/pstack/<path>` | `<pstack>/<path>` when that file exists. Read the local copy and never fetch it. Give the user the URL when they need a link. |
| Transcripts in `~/.cursor/projects/<slug>/agent-transcripts/` | No transcript path is known. Skip a step that reads past transcripts with the line below. |

## Cursor-only features

Antigravity has no Cursor Automations, Bugbot, Cursor cloud agents, or built-in PR tool. When a step needs one, put one
line in your reply, `Skipped in Antigravity: <step>. <reason>.`, then go on to the next step. Do not stop, ask, or
retry. When a later step needs what the skipped step made, such as a URL or a key, leave a placeholder and name it in
the line.

| Cursor | Antigravity |
| -- | -- |
| Cursor Automations: routines, `update_state` calls, `api2.cursor.sh/automations` webhooks, routine wakes, `SendToUser` secret requests | Skip with the line. Use `schedule` only when the step just needs a timer. |
| Bugbot | Bugbot comments on a GitHub PR are ordinary review threads; triage them with the forge command the step gives. Skip a step that starts, waits for, or configures Bugbot when the PR has no Bugbot check or comment. |
| Cursor cloud agents | `environment: "cloud"` maps to a worktree, as in Subagent fields. Skip a step that needs the cloud agent itself. |
| A built-in PR tool | Use the forge command the step gives, such as `gh pr create`. That is not a skip, so write no line. |
