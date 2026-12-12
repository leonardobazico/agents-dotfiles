# Antigravity (`agy`) Plugin Installation

## Intent

Extend the repository's declarative plugin manifest (`plugins/manifest.tsv`) and installer (`scripts/install-plugin.sh`)
to support Antigravity (`agy`), shipping in two vertical phases: `superpowers` first (Phase 1), then `i-have-adhd`
(Phase 2).

## Goals

- Automate `agy` plugin installs through `make install-plugins`, keeping plugin installation out of `link-all`.
- Keep `agy` installs idempotent and updatable on rerun via direct GitHub URLs
  (`agy plugin install https://github.com/<owner>/<repo>`).
- Fail loudly on unsupported `@ref` pins, a missing `agy` CLI, or a non-zero install exit.
- Keep `superpowers-overrides` minimal in `agy` by relying on the already-stowed `~/.gemini/config/AGENTS.md` and
  updating the install-path list in `shared/agents-md/superpowers-overrides.md`.
- Preserve `i-have-adhd`'s opt-in posture in `agy` (skill only, no always-on hook or rule).

## Non-goals

- Supporting pinned `@ref` checkouts through `.cache/plugins/` for `agy`.
- Adding a `harnesses/agy/` stow package, global `~/.gemini/config/hooks.json`, or a stowed `superpowers-overrides`
  plugin.
- Enabling `i-have-adhd` always-on mode.
- Adding a `make uninstall-plugins` target (uninstall stays a deliberate per-harness CLI action per
  `plugins/README.md`).
- Changing `claude`, `codex`, or `opencode` plugin installation behavior.

## Verified Runtime Behavior

Live checks performed on 2026-12-12 against the installed `agy` CLI:

- **Initial install (`obra/superpowers`):** `agy plugin install https://github.com/obra/superpowers` exits `0`, clones
  `https://github.com/obra/superpowers.git`, installs into `~/.gemini/config/plugins/superpowers`, and updates
  `~/.gemini/config/import_manifest.json`.
- **Loaded components (`obra/superpowers`):** `agy plugin list --json` reports `"name": "superpowers"`,
  `"enabled": true`, `"version": "7.1.0"`, `"source": "antigravity"`, 15 skills, 0 hooks, and 0 rules. Because
  `.antigravity-plugin/plugin.json` is a native Antigravity plugin, `hooks/hooks.json` is not staged.
- **Idempotency:** Rerunning `agy plugin install https://github.com/obra/superpowers` exits `0` and replaces the
  existing installation in place (`replaced existing installation`).
- **Validation (`ayghri/i-have-adhd`):** `agy plugin validate .cache/plugins/i-have-adhd --json` reports
  `"manifest": "plugin.json"`, 1 skill, 0 hooks, and 0 rules. Root `AGENTS.md`, `GEMINI.md`, and `hooks/hooks.json` are
  ignored by native plugin discovery.

## Decisions

### 1. Manifest mode: `auto` (selected) vs `manual`

`superpowers` is `manual` on `claude`, `codex`, and `opencode` because each of those uses a non-uniform setup (built-in
marketplace, `opencode.json` package entry, or upstream clone script). `agy` has a uniform one-command CLI install, so
marking `agy` rows `auto` automates both plugins through `make install-plugins` and makes Phase 2 a one-row manifest
addition.

### 2. Source resolution: direct GitHub URL (selected) vs pinned `.cache/plugins/` checkout

`scripts/install-plugin.sh` translates `owner/repo` into `https://github.com/<owner>/<repo>` and passes it to
`agy plugin install`. This matches both upstream repositories' documented `agy` install commands and keeps updates a
single `make install-plugins` rerun. Because direct URLs always track the repository's default branch, `@ref` suffixes
are rejected loudly for `agy` rather than stripped silently.

### 3. `superpowers-overrides` delivery: minimal `AGENTS.md` (selected) vs stowed `agy` plugin

`shared/agents-md/AGENTS.md` and `shared/agents-md/superpowers-overrides.md` already stow to `~/.gemini/config/`.
Because `obra/superpowers` loads 0 hooks in `agy`, there is no `SessionStart` hook competing with `AGENTS.md`. Relying
on `~/.gemini/config/AGENTS.md` matches Codex and OpenCode and avoids introducing a `harnesses/agy/` package; only the
directory list in `shared/agents-md/superpowers-overrides.md` needs `~/.gemini/config` added.

## Design

### Manifest (`plugins/manifest.tsv`)

Keep the four-column tab-separated schema (`plugin`, `harness`, `source`, `install`) and add `agy` as a valid `harness`:

- Phase 1 row: `superpowers	agy	obra/superpowers	auto`
- Phase 2 row: `i-have-adhd	agy	ayghri/i-have-adhd	auto`

### Per-row installer (`scripts/install-plugin.sh`)

1. Accept `agy` in usage and harness validation alongside `claude`, `codex`, and `opencode`.
2. Reuse the existing `owner/repo` validation on `repo="${source_ref%@*}"`.
3. For `agy`:
   - If `source_ref` contains `@`, print an error to stderr naming `source_ref` and exit `1` without running `agy`.
   - Reuse the `command -v "$harness"` check so a missing `agy` binary fails naming `agy` and
     `make install-dependencies` (which installs the `antigravity-cli` cask).
   - Run `agy plugin install "https://github.com/$repo"`.
   - Do not wrap the call in `ensure` / `plugin_present`. Because `agy plugin install` exits `0` when replacing an
     existing plugin, any non-zero exit indicates a real failure (network, repository, or permissions) and must fail the
     run.

### Documentation and shared instructions

- `plugins/README.md`:
  - Add `agy` to the manifest `harness` column and per-harness commands table
    (`agy plugin install https://github.com/<owner>/<repo>`).
  - Note that `agy` rejects `@ref` suffixes and that `agy plugin install` is natively idempotent (replaces in place and
    exits `0`).
  - Document machine-local surfaces under `Named, not owned`:
    - `~/.gemini/config/plugins/<plugin>/` (installed plugin directory, owned by `agy plugin install`)
    - `~/.gemini/config/import_manifest.json` (plugin import manifest, owned by `agy`)
  - Add the `agy` uninstall command (`agy plugin uninstall <plugin>`) under `Why there is no uninstall`.
- `shared/agents-md/superpowers-overrides.md`:
  - Add `~/.gemini/config` to the list of directories where default `AGENTS.md` is installed beside
    `superpowers-overrides.md`.

## Phased Rollout

### Phase 0: Review existing uncommitted changes

Before editing `plugins/manifest.tsv` for Phase 1, review and resolve the two pre-existing local diffs so unrelated
changes stay clean and tests stay green:

1. `scripts/install-dependencies.sh` (adds `antigravity-cli` to `casks=(claude-code codex antigravity-cli)`):
   - Verify `antigravity-cli` resolves as a valid Homebrew cask (`brew info --cask antigravity-cli`) and note whether a
     tap is required.
   - Add `antigravity-cli` to the cask assertion loop in `scripts/tests/install_dependencies_test.sh`.
   - Update the Homebrew cask list in root `AGENTS.md` under `Dependencies`.
   - Decide whether to commit this separately before Phase 1 or keep it paired with Phase 1.
2. `plugins/manifest.tsv` (bumps `i-have-adhd` on `opencode` from `ayghri/i-have-adhd@v0.4.1` to
   `ayghri/i-have-adhd@v0.5.0`):
   - `scripts/tests/opencode_config_test.py` currently asserts `ayghri/i-have-adhd@v0.4.1` and fails against this bump
     until updated to `v0.5.0`.
   - Confirm `v0.5.0` still ships `skills/i-have-adhd/SKILL.md` and `.opencode/command/i-have-adhd.md` (the two paths
     `scripts/install-plugin.sh` copies for OpenCode).
   - Commit the OpenCode pin bump (with `scripts/tests/opencode_config_test.py`) separately before adding the Phase 1
     `agy` row, or revert it if unintended.

### Phase 1: `superpowers`

1. Add `agy` cases to `scripts/tests/install_plugin_test.sh` and `scripts/tests/install_plugins_test.sh` (failing
   first).
2. Implement `agy` support in `scripts/install-plugin.sh`.
3. Add `superpowers	agy	obra/superpowers	auto` to `plugins/manifest.tsv`.
4. Update `plugins/README.md` and `shared/agents-md/superpowers-overrides.md`.
5. Run test suite, linters, and live verification.

### Phase 2: `i-have-adhd`

1. Add `i-have-adhd	agy	ayghri/i-have-adhd	auto` to `plugins/manifest.tsv`.
2. Update the committed-manifest assertion in `scripts/tests/install_plugins_test.sh`.
3. Run tests and live `agy plugin install https://github.com/ayghri/i-have-adhd` (or `make install-plugins`).
4. Confirm via `agy plugin list --json` that `i-have-adhd` is enabled with 1 skill, 0 hooks, and 0 rules.

## Verification

### Automated tests

- `scripts/tests/install_plugin_test.sh` (using a stub `agy` binary on `PATH`):
  - `agy` translates `owner/repo` to `agy plugin install https://github.com/owner/repo`.
  - `agy` rejects `owner/repo@ref`, names the source, and executes no command.
  - Missing `agy` binary fails naming `agy` and `install-dependencies`.
  - Non-zero `agy plugin install` exit fails the run.
- `scripts/tests/install_plugins_test.sh`:
  - Committed manifest dispatches the `agy` `auto` row(s).
- Full repo checks:
  - `scripts/run_tests.sh`
  - `habit-hooks`
  - `pre-commit run` on modified files

### Live checks

- Phase 1: `agy plugin list --json` shows `superpowers` enabled with 15 skills, 0 hooks, 0 rules.
- Phase 2: `agy plugin list --json` shows `i-have-adhd` enabled with 1 skill, 0 hooks, 0 rules.

## Risks

- **Unpinned upstream tracking:** Direct GitHub URLs install the upstream default branch on every `make install-plugins`
  run. If reproducibility or breaking upstream releases become a problem, `agy` can later adopt `.cache/plugins/<repo>`
  checkouts and pass the local directory path to `agy plugin install`.
