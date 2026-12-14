# agents-dotfiles

> `CLAUDE.md` in the same directory is a symlink to `AGENTS.md`. Edit `AGENTS.md` only; `CLAUDE.md` follows
> automatically.

AI agent workflow dotfiles managed via GNU Stow. This repo stores custom skills and prompt templates, and uses stow to
distribute them to agent tool discovery paths.

## Repository Structure

```
agents-dotfiles/
├── AGENTS.md         - This file (repo maintenance guide)
├── Makefile          - GNU Stow-based distribution targets
├── scripts/          - Helper scripts called by the Makefile
├── shared/           - Packages stowed to many targets
│   ├── agents-md/    - Default agent instruction files
│   │   ├── AGENTS.md - Canonical default agent instructions
│   │   └── CLAUDE.md - Symlink alias to `AGENTS.md`
│   └── skills/       - Custom agent skills (source of truth)
│       └── <skill-name>/
│           ├── SKILL.md  - Skill instructions (required)
│           └── ...       - Supporting files (optional)
├── harnesses/        - Packages stowed to exactly one target each
│   └── <harness>/
├── tools/            - Per-tool integrations, stowed per harness
│   └── <tool-name>/
│       ├── README.md     - What the tool owns and what it only names
│       ├── <harness>/    - Files this tool owns in that harness's target
│       └── tests/
├── plugins/          - Plugin declaration (not stowed, installed by the harness CLIs)
│   ├── README.md     - What the package owns and what it only names
│   └── manifest.tsv  - Every plugin and harness pair
├── templates/        - Prompt templates (not stowed, referenced by absolute path)
│   └── *.md
└── docs/
    ├── plans/        - Implementation plans
    └── specs/        - Design specifications
```

Packages are grouped by how they are distributed. `shared/` holds content that is byte-identical across harnesses and
fans out to several target directories. `harnesses/<name>/` holds config unique to one tool and stows to exactly one
target.

## Prerequisites

- [GNU Stow](https://www.gnu.org/software/stow/) (`brew install stow`)

## Dependencies

`make install-dependencies` installs the harness CLIs and the repo toolchain: the `opencode`, `stow`, `gitleaks`,
`pre-commit`, `ruff`, and `jscpd` formulae and the `claude-code`, `codex`, and `antigravity-cli` casks through Homebrew,
then `habit-hooks[python]` and `deptry` as `uv` tools. Those two come from PyPI because the habit-hooks tap publishes no
bottle attestation and `deptry` has no formula. The lists live in `scripts/install-dependencies.sh` rather than in
Makefile variables, because no recipe loops over them.

`brew install` exits 0 for an already-installed package, so the target is re-runnable. Like `setup-rtk`, it stays out of
`link-all`: installing software is deliberate.

`make setup-rtk` installs missing RTK from the Homebrew Core `rtk` formula and upgrades it when Homebrew manages the
existing binary, then initializes its integrations. Other RTK installations remain user-managed. The target stays out of
`link-all` because installing or upgrading software is deliberate.

## Repo Workflow

This is a trunk-based project. Work directly on `main` unless a task explicitly says otherwise.

## Makefile Usage

Run `make help` for the current list of targets, grouped by area. It is generated from the Makefile itself, so it never
drifts. Do not restate the target list here.

Adding a harness costs a directory plus two Makefile variables, with no new recipe: append the name to `HARNESSES` and
define `TARGET_<name>`.

## Pre-Commit

Set up a fresh clone with one command. It runs `make install-dependencies`, then `pre-commit install --install-hooks`:

```bash
make setup-dev
```

That wires three stages, named by `default_install_hook_types`: `pre-commit` for the formatters, linters, and test
suites, `commit-msg` for the conventional-commit check, and `pre-push` for a full-history secret scan.

Normal subjects require `type(scope): subject`; breaking changes use `type(scope)!: subject`. Use any lowercase
alphanumeric scope with single hyphens; use `repo` across areas. Examples: `feat(skills): add reviewer support`,
`chore(pre-commit): update hooks`, `docs(repo): clarify workflow`. The `commit-msg` hook enforces scopes. `fixup!`,
`squash!`, and `amend!` bypass this check; `committed` still validates them.

Secret scanning runs at repo level rather than relying on a machine-global git hook, so a fresh clone is protected:
`gitleaks git --staged --no-banner` on every commit and `gitleaks git --no-banner` over the whole history on every push.
Install `gitleaks` (`brew install gitleaks`) or both hooks fail.

Run the full repo pass when you first set it up or need to recheck everything:

```bash
pre-commit run --all-files
```

Markdown is auto-formatted by the hooks. The Makefile is validated, not auto-formatted, in this initial setup.

`.editorconfig` is the single source of indentation: 2 spaces by default, 4 for Python, tabs for the Makefile. `shfmt`
reads it and rewrites shell scripts, `pretty-format-json` rewrites JSON to match, and `shellcheck` fails on shell
findings without fixing them. `editorconfig-checker` runs last over every text file and fails on anything the formatters
left behind, including heredoc bodies, which `shfmt` never touches.

Two local hooks run the test suites: `shared/skills/count-tokens/scripts/run_tests.sh` (Python) and
`scripts/run_tests.sh` (shell and Python tests for repository scripts, tools, and skill scripts). A skill whose tests
use only the standard library puts `*_test.py` files in `scripts/tests/` and `scripts/run_tests.sh` discovers them. A
skill that needs third-party packages gets its own runner and hook, as `count-tokens` does.

A third local hook, ordered first so its coaching precedes the raw linter output, runs `habit-hooks --since HEAD`, which
checks the uncommitted work (staged, unstaged, and untracked) for structural smells such as oversized functions and
duplication. `.habit-hooks/config.toml` enables the `python` and `generic` plugins; `.jscpd.json` points the duplication
check at the repo's Python and shell instead of jscpd's default `src/`; `.habit-hooks/snooze.json` holds the findings
that predate the hook. A missing detector fails the run rather than passing it.

Use `pre-commit autoupdate` when intentionally refreshing hook versions. Note that `additional_dependencies` pins (e.g.
`mdformat-frontmatter`) are not touched by `autoupdate` and need to be bumped manually.

## Habit Hooks

Run `habit-hooks` before reporting work done, and fix every finding it fails on. Snooze a finding only when the user
agrees.

## Skill Evals

Run a skill's `evals/` cases through the repo scripts, not hand-built commands, so every run uses the same flags:

- Claude: `scripts/run_claude_evals.py shared/skills/<skill> [--case <glob>] [--runs <n>]`. It defaults to
  `--model sonnet`; other flags pass through to `claude plugin eval`.
- Codex:
  `scripts/run_codex_evals.py shared/skills/<skill>/evals --model <model> --repo <repo root> --gate-skill-loaded`. Codex
  defaults to one run. For the baseline, replace `--gate-skill-loaded` with `--without-skill` so skill-use results stay
  informational. Each Codex eval suite needs an `evals/history-revision` file containing the full commit hash to use for
  its workspace.

Iterate on one case with `--runs 1`; run the full suite with `--runs 3` only before committing a skill change.

## Adding a New Skill

Invoke the `superpowers:writing-skills` skill first. It governs how a skill is written, edited, and verified before
deployment. The steps below are the repo-specific wrapper around it: where the directory goes and how it reaches the
discovery paths.

1. Create a directory in `shared/skills/` with a lowercase, hyphenated name:

   ```
   mkdir -p shared/skills/my-new-skill
   ```

2. Add a `SKILL.md` with required YAML frontmatter:

   ```yaml
   ---
   name: my-new-skill
   description: What the skill does and when to use it.
   ---

   Instructions for the agent...
   ```

3. Optionally add supporting files (scripts, templates, references) in the skill directory.

4. Run `make relink-skills` to update symlinks.

5. Commit the new skill.

## Skill Writing Standards

Skill and template content (`SKILL.md`, `shared/skills/templates/*.md`) is a prompt an agent executes, not documentation
a human reads once. Keep it:

- **Concise**: state each rule once. Do not restate a rule already covered by an earlier section or a shared vocabulary
  list.
- **Unambiguous**: pin every term to one concrete definition (exact trigger conditions, exact tag/field names). Avoid
  "usually", "generally", "as needed" where a rule must hold every time.
- **Deterministic**: prefer explicit branches ("if X, do A; otherwise do B") over vague guidance that could be
  interpreted differently across runs. A table beats prose for multi-path logic.

When a skill grows through iteration, re-read it for duplicated phrasing before committing and compact it, the same way
code gets refactored.

**Script mechanical steps** (git ranges, path lookups, template substitution): have the skill call a script instead of
describing the procedure in prose. Scripts are testable and repeatable; prose is re-interpreted each run and drifts.
Reserve prose for judgment calls. Reference: `subagent-driven-development`'s `scripts/` directory.

## Agent Config Distribution

- `shared/agents-md/AGENTS.md` is the canonical source for installed default agent instructions.
- `shared/agents-md/CLAUDE.md` is a symlink alias to `AGENTS.md`.
- `make link-agents-md` stows this package to `~/.agents`, `~/.claude`, `~/.codex`, and `~/.gemini/config`.
- `make unlink-agents-md` removes those symlinks.
- `make relink-agents-md` refreshes those symlinks after edits.

This is separate from the repo-root `AGENTS.md` and `CLAUDE.md`, where `CLAUDE.md` remains a symlink that follows
`AGENTS.md`.

## Harness Config Distribution

Each `harnesses/<name>/` package stows to exactly one target:

| Package | Target |
| -- | -- |
| `harnesses/claude` | `~/.claude` |
| `harnesses/opencode` | `~/.config/opencode` |
| `harnesses/codex` | `~/.codex` |

Targets are not derivable from the harness name: OpenCode reads `~/.config/opencode`, not `~/.opencode`.

Every harness and tool recipe delegates to `scripts/stow-package.sh <action> <package_dir> <target_dir>`, which owns the
order the steps run in. `link` and `relink` adopt before stowing; `unlink` unstows before restoring. Keeping that order
in one script is why the recipes are one line each, and why a new package axis costs variables rather than another copy
of the sequence.

Every stow it runs uses `--no-folding`, so a directory the harness manages stays a real directory in the target rather
than becoming a symlink into this repo. Without it, stow folds `~/.claude/hooks` into a single link, and a hook added
there by another tool would land inside this working tree.

Adoption runs through `scripts/adopt-harness.sh`. For each file in the package it inspects the live path and branches:

| Live path is | Action |
| -- | -- |
| Absent | Nothing; stow creates the link |
| A real file | Moved to `<name>.bak`, then stowed |
| A symlink resolving to this package's own file | Left alone; already adopted |
| Anything else | Fails loudly and changes nothing |

Ownership is the package file itself, not the repository. A symlink to some other file in this repo is refused here with
a message naming both paths, rather than surviving adoption and failing as a stow conflict a step later.

An existing `.bak` is never overwritten. If one is present while the live path is still a real file, the target fails,
because the older backup is the true pre-migration state.

Unlinking reverses the migration: it unstows, then calls `scripts/restore-harness.sh` to move each `<name>.bak` back to
its live path. A live path that something else already occupies keeps its `.bak`, and the script says so on stderr
instead of overwriting.

A harness package holds only what encodes that tool's own contract: its config schema, its hook protocol. Content that
any harness would use byte for byte stays in `shared/`. `superpowers-overrides.md` ships from `shared/agents-md` for
that reason, while the SessionStart hook that injects it stays in `harnesses/claude`, because the JSON envelope it emits
is Claude Code's. The two are siblings only after stowing, since both packages land in `~/.claude`; in this repo they
sit in different directories.

These config files are live. Claude Code writes through the symlink whenever `/config` runs or a plugin is toggled, so
those writes appear as a diff in this repo. That is the point of versioning them. Secrets never belong here:
`~/.claude/settings.local.json` stays unmanaged and machine-local, and `harnesses/claude/settings.local.json` is
gitignored so a stray copy cannot be committed.

A harness target may also receive files from a tool package, which is why a stow conflict under `~/.codex` can name a
path in `tools/`. When a file moves between packages, restow the package losing it before the one gaining it. Stow will
not create a link over a path another package still owns, and the losing package's restow then removes what the gaining
one could not place.

## Tools

`tools/<name>/` packages a third-party tool's integration across harnesses: the files it owns, its setup script, and its
tests. Each tool package stows per harness, so `tools/<name>/codex` stows to `TARGET_<name>_codex`. Setup targets stay
out of `link-all`, because installing a tool is a deliberate act.

A tool package holds only files where the tool is the sole owner of the target path. Fragments inside shared files, such
as a hook entry in `harnesses/claude/settings.json`, stay where they are; the tool's README names them instead.

Read `tools/<name>/README.md` before changing anything a tool touches. It lists what the package owns and what it only
names, including surfaces that are generated and not versioned.

Adding a tool costs a directory plus three Makefile variables, with no new recipe: append the name to `TOOLS`, list its
harnesses in `TOOL_TARGETS_<name>`, and define one `TARGET_<name>_<harness>` per harness. A tool listed in `TOOLS` with
no `TOOL_TARGETS_<name>` fails the tool targets loudly rather than linking nothing.

## Plugins

`plugins/manifest.tsv` declares every plugin and harness pair: its source, and whether this repo installs it.
`make install-plugins` installs the rows marked `auto`; `manual` records a working install this repo does not automate,
and `skip` records one deliberately left out. Adding a plugin costs a manifest row, with no new recipe.

Read `plugins/README.md` before changing anything a plugin touches. It lists the per-harness commands, the surfaces this
repo names but does not own, and why there is no uninstall target.

OpenCode's `i-have-adhd` auto row installs by copying the skill and command out of a pinned checkout rather than stowing
them. Superpowers is a manual package loaded through V2's `plugins` field in `harnesses/opencode/opencode.json`;
`plugins/README.md` names the copy destinations.

Plugin state is imperative and machine-local, so stow cannot own it. One exception leaks into the repo:
`claude plugin marketplace add` and `claude plugin install` write `extraKnownMarketplaces` and `enabledPlugins` into
`~/.claude/settings.json`, which is the stow symlink, so installing a Claude Code plugin produces a committed diff in
`harnesses/claude/settings.json`. That is the same behavior `tools/rtk/README.md` records for `rtk init`.

## Skills Distribution

Skills are distributed to three paths via GNU Stow:

- **`~/.agents/skills/`**: Discovered by OpenCode, GitHub Copilot CLI, and OpenAI Codex CLI.
- **`~/.claude/skills/`**: Discovered by Claude Code (also by OpenCode and Copilot as a secondary path).
- **`~/.gemini/config/skills/`**: Discovered by Antigravity.

Each skill directory in `shared/skills/` becomes a symlink at the target paths. For example:

```
~/.agents/skills/ask-agents-for-feedback -> <repo>/shared/skills/ask-agents-for-feedback
~/.claude/skills/ask-agents-for-feedback -> <repo>/shared/skills/ask-agents-for-feedback
~/.gemini/config/skills/ask-agents-for-feedback -> <repo>/shared/skills/ask-agents-for-feedback
```

Templates in `templates/` are not stowed. Reference them by absolute path
(`/Users/<user>/agents-dotfiles/templates/...`).
