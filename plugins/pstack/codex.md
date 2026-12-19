# pstack in Codex

pstack skills use Cursor names. In Codex, read this file once per session, then map each Cursor name in a skill with the
tables below. `<pstack>` means the folder that holds `skills/` and `docs/`: the newest version folder under
`~/.codex/plugins/cache/agents-dotfiles-adapted/pstack/`. If a Cursor field has no row, drop it and say so. Never pass a
field or value the tool schema rejects.

## Tools

| Cursor | Codex |
| -- | -- |
| `Task` | `spawn_agent`, then `wait_agent` for its result. `send_message` or `followup_task` continues it; `interrupt_agent` stops it. |
| `AskQuestion` | `request_user_input`. In `codex exec` it is absent, so ask in plain text. |
| Open a todolist, or copy steps into the todolist tool | Use `update_plan` if the session offers it. Otherwise keep the list in your reply and update it at each phase. |
| Run another pstack skill (`/name` or "the **name** skill") | Read `<pstack>/skills/<name>/SKILL.md` and follow it. When you tell the user to type it, write `$pstack:<name>`. |
| `Grep`, `Glob`, file reads | `exec_command` with `rg`, `rg --files`, or `sed -n`. |
| File edits | `apply_patch`. |

## Subagent fields

| Cursor | Codex |
| -- | -- |
| `subagent_type: generalPurpose` | A plain `spawn_agent` call. |
| `poteto-agent` | `spawn_agent` whose brief starts with: "Read `<pstack>/skills/poteto-mode/SKILL.md` in full, including its Principles index, before any work." Give the absolute path. |
| `comment-sicko` | `spawn_agent` whose brief asks it to delete every comment the `no-comments` skill would delete, and to read `<pstack>/skills/no-comments/SKILL.md` first. |
| `readonly: true` | Say "do not edit files" in the brief, then check `git status` afterward. |
| `environment: "cloud"` | Tell the worker to run `git worktree add` on a new branch and work there. Name the branch or commit. |
| `environment: "local"`, `run_in_background` | Omit. |
| `cloud_base_branch: <b>` | Tell the worker to check out `<b>` first. |
| `resume` | `followup_task` on the same agent when it still runs; otherwise spawn a new agent and paste the earlier result into its brief. |
| `file_attachments` | List the paths in the brief. |

## Models

| Cursor | Codex |
| -- | -- |
| Any model slug, `auto`, or `inherit-parent` | Call `list_agent_models` once. Pass a listed model only when it clearly matches the role's tier; otherwise omit the model so the agent runs on the session model, and say so. |
| A Claude, Gemini, or other non-OpenAI slug | Omit the model and say so. |
| The `pstack-models.mdc` rule | Codex has no rule folder for it. Use the skill's default role mapping above. |

## setup-pstack

Do not write a model rule. Report the models `list_agent_models` returns and say that Codex runs every role on the
session model or a model from that list, as the Models table says.

## Paths

| Cursor | Codex |
| -- | -- |
| `.cursor/skills/`, `~/.cursor/skills/` | `.agents/skills/`, `~/.agents/skills/` |
| `~/.cursor/plugins/`, `.cursor-plugin/plugin.json` | `~/.codex/plugins/cache/`, `.codex-plugin/plugin.json` |
| `.cursor/rules/*.mdc`, always-applied rules | `AGENTS.md`. Codex never reads `.mdc` files. |
| `https://github.com/cursor/plugins/blob/main/pstack/<path>` | `<pstack>/<path>` when that file exists. Read the local copy and never fetch it. Give the user the URL when they need a link. |
| Transcripts in `~/.cursor/projects/<slug>/agent-transcripts/` | `~/.codex/sessions/<year>/<month>/<day>/rollout-*.jsonl`. The newest file whose recorded working directory is this workspace is the current session. Read only this workspace's sessions. |

## Cursor-only features

Codex has no Cursor Automations, Bugbot, Cursor cloud agents, or built-in PR tool. When a step needs one, put one line
in your reply, `Skipped in Codex: <step>. <reason>.`, then go on to the next step. Do not stop, ask, or retry. When a
later step needs what the skipped step made, such as a URL or a key, leave a placeholder and name it in the line.

| Cursor | Codex |
| -- | -- |
| Cursor Automations: routines, `update_state` calls, `api2.cursor.sh/automations` webhooks, routine wakes, `SendToUser` secret requests | Skip with the line. |
| Bugbot | Bugbot comments on a GitHub PR are ordinary review threads; triage them with the forge command the step gives. Skip a step that starts, waits for, or configures Bugbot when the PR has no Bugbot check or comment. |
| Cursor cloud agents | `environment: "cloud"` maps to a worktree, as in Subagent fields. Skip a step that needs the cloud agent itself. |
| A built-in PR tool | Use the forge command the step gives, such as `gh pr create`. That is not a skip, so write no line. |
