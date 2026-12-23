---
name: generate-change-review
description: Use when a human wants an interactive HTML report to review git changes (a branch diff, commit range, single commit, staged changes, or uncommitted work) and see which verifications to run.
---

# generate-change-review

Generates a single-file, offline interactive HTML review report for any set of git changes. Bundled Python scripts
handle diff extraction, net-diff deduplication, non-tracked output routing, and HTML rendering; you own step grouping,
verification runs, and review annotations.

`<skill dir>` is this skill's directory. `<scratch>` is a session temp directory outside git. Never hand-write the
report HTML or save it to a git-tracked path.

## 1. Resolve the review target

Pick the target flag from what the user asked to review. Never assume `main` or `origin/main` unless the user named it.

| User refers to | Target flag |
| -- | -- |
| Branch diff or commit range (for example `develop..feat/x`, `a1b2..c3d4`) | `--range <rev-range>` |
| Single commit | `--commit <rev>` |
| Staged changes only | `--staged` |
| Uncommitted or working-tree changes (staged + unstaged + untracked) | `--uncommitted` |
| Subset of paths on any target | Append `--files <path>...` |

If the user did not specify which changes to review and more than one candidate exists (for example both unpushed
commits and uncommitted edits), ask one clarifying question before running.

## 2. Inspect the exact net diff

Run from the repository root:

```bash
python3 <skill dir>/scripts/inspect_changes.py --repo . <target-flag>
```

Read the JSON output:

- `files`: every net-changed file with inferred `role` (`config`, `prod`, `docs`, `test`), `state`, `+add`/`-del`.
- `commits`: commits in scope (empty for `--staged` and `--uncommitted`).
- `meta.zeroNetDiffPaths`: files touched by intermediate commits whose net diff is empty. Do not put these paths in any
  step's `files` (they are not in the net diff); mention them in `historyNote`.
- `meta.snapshotId`: content hash of the inspected diff; optionally set `"snapshotId"` in the spec to fail fast if the
  working tree changes before rendering.
- `meta.suggestedOutputPath`: default non-tracked output path (existing gitignored `.scratches/`, `.scratch/`, or
  `.tmp/` directory if present and ignored; otherwise `<temp>/change-reviews-<uid>/<repo>/<slug>-review.html`).

Read the relevant diffs before authoring the spec so step summaries and checks reflect real code.

## 3. Run checks you can run, classify every check honestly

Run every fast, non-destructive verification available in your environment (tests, linters, type checks, secret scans,
hygiene checks) against the target before writing the spec. Never hand the user a check you could run yourself.

Classify every verification into one of four tiers:

| Tier | Value | Put here when | Required evidence |
| -- | -- | -- | -- |
| Tier 1 | `must-run` | Requires user credentials, network, external daemon, interactive UI, or failed/blocked in your sandbox | Explain in `why` why the user must run it |
| Tier 2 | `agent-verified` | You ran it on the current target and it passed | Exact `observed` output (script rejects empty `observed`) |
| Tier 3 | `spot-check` | Optional sanity check before finalizing | Exact copyable `command` and `expected` result |
| Tier 4 | `post-action` | Runs after merge, push, or commit (rollout, branch/worktree cleanup) | Exact copyable `command` and `expected` result |

## 4. Author the review spec JSON

Write `<scratch>/review-spec.json` matching this contract:

```json
{
  "title": "Review: <short topic>",
  "steps": [
    {
      "id": "config-wiring",
      "title": "Configuration and entrypoints",
      "shortTitle": "Config",
      "why": "One or two sentences stating what this step changes.",
      "lookFor": ["Concrete invariant or edge case to verify while reading."],
      "historyNote": "Optional note for zeroNetDiffPaths or commit-order constraints.",
      "callout": {"tone": "warn", "label": "LIVE IMPACT", "text": "Optional risk banner."},
      "supersededFiles": ["docs/old-spec.md"],
      "files": ["config.toml", "src/app.py", "tests/app_test.py"]
    }
  ],
  "verifications": [
    {
      "id": "t1-fetch",
      "tier": "must-run",
      "stepId": "config-wiring",
      "title": "Check remote base before merging",
      "why": "Requires network/SSH credentials outside the sandbox.",
      "who": "You",
      "command": "git fetch origin && git status -sb",
      "expected": "No behind commits."
    }
  ],
  "findings": [
    {"severity": "Important", "problem": "...", "foundBy": "Reviewer", "fix": "..."}
  ],
  "rulings": [
    {"id": "r-1", "decision": "...", "costIfWrong": "...", "contested": true}
  ],
  "deferred": [
    {"id": "d-1", "text": "Minor follow-up item the user can toggle to request a fix."}
  ],
  "followUp": {
    "steps": [{"id": "f-1", "title": "...", "detail": "...", "command": "..."}],
    "cleanup": [{"id": "c-1", "title": "...", "detail": "...", "command": "..."}]
  }
}
```

Grouping rules:

- Assign every path from `inspect_changes.py`'s `files` to **exactly one** step (the renderer exits 2 on any missing or
  duplicate path, duplicate step/verification ID, or unknown `stepId`).
- Optional top-level `roleOverrides` (`{"path": "config"|"prod"|"docs"|"test"}`) overrides inferred roles; optional step
  `color` takes a 6-digit hex value (`#rrggbb`).
- Order steps by blast radius: live config and wiring first, core production code next, docs and specs last.
- Keep `findings`, `rulings`, `deferred`, and `followUp` omitted or empty when unused; the UI hides empty tabs
  automatically.
- Put contested decisions in `rulings` with `"contested": true` and minor open items in `deferred` so the user can mark
  them `REVISIT` or `Fix` and export them as Markdown.

## 5. Render and verify the report

```bash
python3 <skill dir>/scripts/render_report.py --repo . <target-flag> --spec <scratch>/review-spec.json
```

Pass `--output <path>` only if the user requested a specific non-tracked location. The script refuses any path inside
the repo that is not gitignored. Pass `--allow-tracked` only if the user explicitly confirms they want the HTML file
tracked in git; a request for a convenient path in the repo root is not a request to track it.

After rendering:

1. Confirm `render_report.py` exited 0 and note its returned `outputPath`, `steps`, `filesChanged`, `mustRunChecks`, and
   `verifiedChecks`.
2. Confirm `git status --porcelain` matches what it was before you ran (report did not pollute git).
3. Reply to the user with the exact `outputPath` (plus `open <outputPath>`), the step summary, and the exact list of
   Tier 1 `must-run` checks.

## Common mistakes

| Mistake | Fix |
| -- | -- |
| Hand-writing HTML or creating a one-off generator script | Always render through `render_report.py` |
| Hardcoding `origin/main..HEAD` | Derive the target flag strictly from the user's request |
| Writing the report into a tracked repo folder | Rely on `render_report.py`'s default non-tracked path |
| Putting runnable tests in Tier 1 without trying them | Run available checks first; put passing runs in Tier 2 with `observed` output |
| Rendering rulings or deferred items as plain prose inside `why` | Put them in `rulings` and `deferred` so the UI makes them interactive and exportable |
