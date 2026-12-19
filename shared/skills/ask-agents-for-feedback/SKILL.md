---
name: ask-agents-for-feedback
description: "Use ONLY when the user explicitly asks for AI peer review from multiple CLIs. Never invoke automatically or proactively. Orchestrates parallel readonly invocations, collects feedback, and hands off to consolidation."
---

# ask-agents-for-feedback

Run parallel, readonly peer review across multiple CLI agents and collect their independent feedback.

## When To Use

Run only when the user explicitly requests multi-CLI peer review. Never trigger automatically, proactively, or as a side
effect of another task.

Use when you want independent review from multiple AI CLIs for an artifact such as:

- Documents
- Code
- Plans
- PRs
- Designs

## Inputs

- `artifact` — required; reference to what is being reviewed. Accepts a filesystem path, PR identifier, branch name,
  specific commit, design reference, or freeform description.
- `artifactType` — required; one of `DOCUMENT`, `CODE`, `PLAN`, `PR`, `DESIGN`, `OTHER`
- `relevantPaths` — optional; list of files/directories the reviewer should start from. Reviewers may explore beyond
  these as needed.
- `focusAreas` — optional; specific review focus areas
- `constraints` — optional; constraints reviewers should respect

## Running A Reviewer

Run `<skill-dir>/scripts/review.py`, where `<skill-dir>` is this skill's absolute directory, once per agent and from the
root of the repository under review: every reviewer starts in the caller's working directory, and relative `--path`
values resolve there. It fills `../templates/request-feedback.template.prompt.md` from the inputs and runs that agent's
read-only wrapper, so never build the prompt yourself.

| Input | Argument |
| -- | -- |
| Agent | `<agent>`, first positional, a name from the Agents table |
| `artifact` | `--artifact <ref>` (required, not blank) |
| `artifactType` | `--type <TYPE>` (required) |
| `relevantPaths` | `--path <path>`, once per path |
| `focusAreas` | `--focus <text>`, once per area |
| `constraints` | `--constraint <text>`, once per constraint |

```bash
python3 <skill-dir>/scripts/review.py codex --artifact 'git diff 9de1c3e' --type CODE \
  --path scripts/codex.py --focus 'read-only guarantees'
```

Pass `--add-dir <dir>` only to review a directory outside the working directory. Its effect depends on the agent:
`claude`, `copilot`, and `agy` add it as a readable directory (repeatable); `opencode` runs in it instead of the working
directory and accepts one; `codex` already reads every path under its read-only sandbox, so it gains nothing.

Exit status `127` means the agent's CLI is not on `PATH`: report it and skip that agent. The other statuses are `2` for
a usage error, `126` when the CLI cannot be executed, `128 + N` when it is killed by signal `N`, and otherwise the CLI's
own status.

## Self-Detection

Identify which agent you are (from the Agents table below) and remove yourself from the reviewer list. Do not invoke
yourself recursively. If all other agents subsequently fail, see `Execution` step 5 for the self-review fallback.

## Agents

| Agent | Read-only guarantee |
| -- | -- |
| `claude` | Reads files and runs read-only git only; ignores settings files and MCP servers |
| `codex` | Read-only sandbox with approvals `never`; ignores user config, rules, apps, and plugins, so no MCP tools |
| `opencode` | Inline `review` agent: reads and read-only git only; project config ignored |
| `copilot` | Best effort: denies writes, mutating git, and saved approvals; shell redirection can still write files |
| `agy` (Antigravity) | Best effort: allows every file read, denies file writes and mutating commands by name; its guardian may run unlisted commands; redirection and `git --output` can still write |

## Preflight Checks

If `artifact` is a filesystem path, verify it exists and is readable. If not, abort. For non-path artifacts (PR, branch,
commit, design, freeform), skip this check.

## Execution

1. Run all remaining CLIs in parallel as subagents.
2. Capture `CLI name`, `raw output`, and `status` for each invocation.
3. Apply a 10-minute timeout per invocation. Before killing a process that hits the timeout, ask the user whether to
   terminate or wait longer.
4. If a CLI errors, capture it and continue. Do not retry or guess alternate flags. Partial failure is acceptable —
   return all collected outputs alongside the failures.
5. If every other CLI fails (all-fail fallback), ask the user whether to perform a self-review via the current CLI
   before producing the final output.

## Output

Present each CLI's feedback labeled by name:

```
## Claude

<claude's feedback>

## Antigravity

<antigravity's feedback>

## Codex

<codex's feedback>

## Copilot

<Copilot's feedback>

## OpenCode

<OpenCode's feedback>
```

Then run the consolidation handoff step.

## Consolidation Handoff

Read `../templates/consolidate-feedbacks.template.prompt.md` (relative to this skill's directory) and execute its
instructions yourself, treating the collected feedback as input. Do not print the template text to the user — produce
the consolidated report it describes.

## Guardrails

- Never use judgmental or blaming language.
- Prefer concrete examples over vague statements.
- Mark uncertainty explicitly (e.g., "I'm not sure, but…").
