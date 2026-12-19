# pstack in OpenCode

pstack skills use Cursor names. In OpenCode, read this file once per session, then map each Cursor name in a skill with
the tables below. pstack installs in two places: its skills in `~/.config/opencode/skills/<name>/`, and its docs and
README in `~/.config/opencode/pstack/`. `<pstack>/skills/<name>` means `~/.config/opencode/skills/<name>`; any other
`<pstack>/<path>` means `~/.config/opencode/pstack/<path>`. If a Cursor field has no row, drop it and say so. Never pass
a field or value the tool schema rejects.

## Tools

| Cursor | OpenCode |
| -- | -- |
| `Task` | `subagent`. Pass the `sessionID` it returns to continue the same child. |
| `AskQuestion` | `question`. In `opencode run` it cannot reach the user, so ask in plain text. |
| Open a todolist, or copy steps into the todolist tool | Use a todo tool if the session offers one. Otherwise keep the list in your reply and update it at each phase. |
| Run another pstack skill (`/name` or "the **name** skill") | `skill` with the skill's folder name as its ID, or `read` its `SKILL.md`. |
| `Grep`, `Glob` | `grep`, `glob`. |
| Shell | `shell`. |

## Subagent fields

| Cursor | OpenCode |
| -- | -- |
| `subagent_type: generalPurpose` | `subagent` with agent `general`. It cannot launch more subagents. |
| `poteto-agent` | `subagent` with agent `general`, whose prompt starts with: "Load the `poteto-mode` skill and read it in full, including its Principles index, before any work." |
| `comment-sicko` | `subagent` with agent `general`, whose prompt asks it to load the `no-comments` skill and delete every comment that skill would delete. |
| `readonly: true` | `subagent` with agent `explore`. |
| `environment: "cloud"` | Tell the worker to run `git worktree add` on a new branch and work there. Name the branch or commit. |
| `environment: "local"`, `run_in_background` | Omit. Subagents already run in the background. |
| `cloud_base_branch: <b>` | Tell the worker to check out `<b>` first. |
| `resume` | Call `subagent` again with the earlier `sessionID`. |
| `file_attachments` | List the paths in the prompt. |

## Models

| Cursor | OpenCode |
| -- | -- |
| Any model slug, `auto`, or `inherit-parent` | The `subagent` tool takes no model. Omit it, so the child runs on the session model or its agent's configured model, and say so when the skill named a specific model. |
| The `pstack-models.mdc` rule | OpenCode has no rule file for it. Use the session model for every role. |

## setup-pstack

Do not write a model rule. Say that OpenCode runs every pstack role on the session model, or on a model set per agent in
`opencode.json`.

## Paths

| Cursor | OpenCode |
| -- | -- |
| `.cursor/skills/`, `~/.cursor/skills/` | `.opencode/skills/`, `~/.config/opencode/skills/` |
| `~/.cursor/plugins/`, `.cursor-plugin/plugin.json` | `~/.config/opencode/pstack/`. pstack is installed as copied files, not a plugin. |
| `.cursor/rules/*.mdc`, always-applied rules | `AGENTS.md`. OpenCode never reads `.mdc` files. |
| `https://github.com/cursor/plugins/blob/main/pstack/<path>` | The local path above when that file exists. Read the local copy and never fetch it. Give the user the URL when they need a link. |
| Transcripts in `~/.cursor/projects/<slug>/agent-transcripts/` | No transcript path is known. Skip a step that reads past transcripts with the line below. |

## Cursor-only features

OpenCode has no Cursor Automations, Bugbot, Cursor cloud agents, or built-in PR tool. When a step needs one, put one
line in your reply, `Skipped in OpenCode: <step>. <reason>.`, then go on to the next step. Do not stop, ask, or retry.
When a later step needs what the skipped step made, such as a URL or a key, leave a placeholder and name it in the line.

| Cursor | OpenCode |
| -- | -- |
| Cursor Automations: routines, `update_state` calls, `api2.cursor.sh/automations` webhooks, routine wakes, `SendToUser` secret requests | Skip with the line. |
| Bugbot | Bugbot comments on a GitHub PR are ordinary review threads; triage them with the forge command the step gives. Skip a step that starts, waits for, or configures Bugbot when the PR has no Bugbot check or comment. |
| Cursor cloud agents | `environment: "cloud"` maps to a worktree, as in Subagent fields. Skip a step that needs the cloud agent itself. |
| A built-in PR tool | Use the forge command the step gives, such as `gh pr create`. That is not a skip, so write no line. |
