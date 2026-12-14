# plugins

Plugin installation for every harness this repo manages. Plugin state is imperative: it lives in files the harness CLIs
own, with absolute paths and timestamps, so stow cannot own it. `make install-plugins` drives the CLIs instead, the same
way `make setup-rtk` drives `rtk init`.

## Owned

| File | Purpose |
| -- | -- |
| `manifest.tsv` | Every plugin and harness pair: source, and whether this repo installs it |
| `<plugin>/<harness>.md` | Adapter for a Cursor plugin on a harness its authors do not ship for (see Adapted plugins) |
| `<plugin>/skills.txt` | Skills of a plugin installed as plain skill folders on every harness (see Subset plugins) |

`scripts/install-plugins.sh` parses the manifest and delegates each `auto` row to `scripts/install-plugin.sh`, which
owns the per-harness CLI sequence.

## The manifest

Tab separated, four columns, `#` comments and blank lines ignored.

| Column | Meaning |
| -- | -- |
| `plugin` | Plugin name as its harness CLI names it |
| `harness` | `agy`, `claude`, `codex`, or `opencode` |
| `source` | Marketplace or package reference, or `-` when unused |
| `install` | `auto`, `manual`, or `skip` |

`install` values:

- `auto`: `make install-plugins` installs this row.
- `manual`: a working install this repo does not automate. Recorded so the manifest is the full picture of what a
  harness runs.
- `skip`: deliberately not installed.

A `manual` or `skip` row's `source` is documentation only. The marketplace name is derived from the repo name of an
`owner/repo` source. For Claude Code, the installer prefers the name `claude plugin marketplace list --json` shows for
that repo, because a marketplace names itself in its own manifest (`cursor/plugins` is `cursor-plugins`). These rules
apply to `auto` rows alone, which is why `superpowers` records a bare marketplace name for Claude Code and a package
spec for OpenCode.

A row separated by spaces instead of tabs, a row with the wrong column count, and an unknown `install` value each fail
naming the file and line rather than installing nothing quietly.

Plugins from one repo share its checkout and can name each other's skills, so their pinned refs must agree. When two
`auto` rows for different plugins pin the same `owner/repo` to different refs, the run fails before it installs any row,
naming both lines. One plugin can still pin a different ref per harness, as `i-have-adhd` does. Unpinned rows and
sources that are not `owner/repo` are exempt.

## Per-harness commands

| Harness | Commands |
| -- | -- |
| `agy` | `agy plugin install https://github.com/<owner>/<repo>`, then `agy plugin list --json` |
| `claude` | `claude plugin marketplace add <owner/repo[#ref]> --scope user`, then `claude plugin install <plugin>@<marketplace> --scope user --yes` |
| `codex` | `codex plugin marketplace add <source>`, then `codex plugin add <plugin>@<marketplace>` |
| `opencode` | `git clone`/`git fetch` plus `git checkout <ref>` into `.cache/plugins/<repo>`, then two file copies |
| anything else | fails, naming the harness, changing nothing |

Rows of adapted and subset plugins replace these commands, as their sections below describe.

Antigravity (`agy`) installs directly from the GitHub URL and replaces an existing installation in place with exit code
`0`, so a non-zero install exit fails the run without a listing fallback. After a successful install,
`agy plugin list --json` must show an entry whose `name` equals the manifest `plugin` column, enabled or not; otherwise
the run fails and leaves the installed plugin in place. Pinned `@ref` suffixes are rejected rather than silently
stripped.

Codex accepts `owner/repo[@ref]` as its source argument, so the `@ref` suffix is passed verbatim and `--ref` is never
used. The suffix is stripped when deriving the marketplace name.

Claude Code spells a pinned source `owner/repo#ref`, so the installer passes a row's `owner/repo@ref` to
`claude plugin marketplace add` as `owner/repo#ref`. Claude Code refuses to add a marketplace that its settings declare
at another ref. For a pinned row, the installer first reads the marketplace's ref from
`claude plugin marketplace list --json`. When the marketplace is listed at another ref or with no ref, the installer
repins it:

1. It prints one stderr line that names the marketplace, the old ref, and the new ref.
2. It runs `claude plugin marketplace remove <marketplace> --scope user`.
3. It adds the marketplace at the new ref and installs the row's plugin.

Removing a marketplace uninstalls every plugin from it. Each manifest row reinstalls its own plugin. A plugin from that
marketplace that no manifest row names stays uninstalled. An unpinned row never removes a marketplace.

Neither Claude nor Codex documents its exit code for an already-added marketplace or an already-installed plugin, so a
step that reports failure is accepted only when the harness's own `list` output shows the state that step was meant to
create. For a Claude Code marketplace, that state includes the ref. A pinned row needs the listing to show the row's
ref, and an unpinned row needs the listing to show no ref. Anything else fails.

### OpenCode

The OpenCode `i-have-adhd` package has no loadable plugin entry point, so its manifest installer copies the skill and
slash command and nothing else. Superpowers and `opencode-beads` are plugin packages loaded through OpenCode V2's
`plugins` field; this repo records them as `manual` in the manifest and pins them in `harnesses/opencode/opencode.json`:

| Source in the checkout | Destination |
| -- | -- |
| `skills/<plugin>/SKILL.md` | `<config>/skills/<plugin>/SKILL.md` |
| `.opencode/command/<plugin>.md` | `<config>/commands/<plugin>.md` |

`<config>` is `${XDG_CONFIG_HOME:-$HOME/.config}/opencode`. The installer reads that variable because OpenCode does,
while `TARGET_opencode` in the Makefile hardcodes `$(HOME)/.config/opencode`.

The checkout is pinned by the manifest row's `@ref` and lives in `.cache/plugins/<repo>`, which is gitignored and sits
outside the config root so nothing unmanaged appears beside OpenCode's own files. Rerunning `make install-plugins`
fetches, resets to the pinned ref, and recopies, so updating is a manifest edit followed by a rerun.

Each file is written to a sibling `.tmp` path and renamed, so an interrupted run leaves no half-written skill. There is
no CLI listing to confirm against, so the post-condition is both destination files existing and matching the checkout.

Upstream's always-on mode is deliberately not installed: it needs the vendor-plus-loader route and a
`<config>/.i-have-adhd-always` flag, and this repo configures neither. OpenCode may still invoke an installed skill on
its own, which the V2 `permissions` rule for `skill` with effect `ask` in `harnesses/opencode/opencode.json` keeps
visible by asking first.

## Adapted plugins

pstack is a Cursor plugin whose authors ship a Claude Code build and nothing else. A file at
`plugins/<plugin>/<harness>.md` marks that harness's row as adapted: the installer pins the checkout from the row's
`owner/repo@ref`, takes the Claude Code build at `harness/<plugin>/claude-code`, and
`scripts/assemble_adapted_plugin.py` copies it into `.cache/plugins/adapted/<harness>/`. The copy drops the Claude Code
adapter and subagent files, adds `<harness>.md` as `docs/harness/<harness>.md`, and repoints each skill's "In Claude
Code, read the adapter" line at it. Assembly fails when no skill carries that line, because upstream changed its wording
and every skill would lose its adapter silently.

| Harness | Installs from | Invocation |
| -- | -- | -- |
| `codex` | local marketplace `agents-dotfiles-adapted` at `.cache/plugins/adapted/codex` | `$pstack:<name>` |
| `agy` | `agy plugin install .cache/plugins/adapted/agy/<plugin>` | `/<name>` |
| `opencode` | copies into `<config>/skills/<name>/` and `<config>/<plugin>/`, tracked in `installed-skills.txt` | `skill` tool |

Antigravity hides a skill marked `disable-model-invocation: true` from slash commands as well as from the model, so its
copy drops that flag; Antigravity then lists every pstack skill to the model. The OpenCode installer refuses to
overwrite a skill folder it did not create, and a rerun removes skills a new pstack version dropped. Updating is a
manifest `@ref` edit followed by `make install-plugins`. Each adapter is ours to keep in step with pstack's Cursor
names.

## Subset plugins

pstack sends agents to three skills from Cursor's `cursor-team-kit` plugin: `deslop`, `control-ui`, and `control-cli`. A
file at `plugins/<plugin>/skills.txt` marks every harness row of that plugin as a subset install. The file lists one
skill name per line, and `#` comments and blank lines are ignored. A plugin with both `skills.txt` and an adapter fails,
naming both.

For a subset row, `scripts/install-plugin.sh` pins the checkout from the row's `owner/repo@ref`. That is the same
`.cache/plugins/<repo>` checkout that pstack's adapted rows use. Then `scripts/install_skill_subset.py` copies each
listed `<plugin>/skills/<name>/` folder into the skills directory of the harness. No harness plugin CLI runs, so nothing
is written to `harnesses/claude/settings.json`, and each skill keeps its plain name, such as `/deslop`. The Antigravity
ban on pinned refs applies to `agy plugin install` alone, so subset rows can pin a ref on `agy`.

| Harness | Skills directory |
| -- | -- |
| `claude` | `~/.claude/skills` |
| `codex` | `~/.agents/skills` |
| `agy` | `~/.gemini/config/skills` |
| `opencode` | `<config>/skills` |

The installer lists what it copied in a ledger, `<skills dir>/.<plugin>-installed-skills.txt`. It refuses to overwrite a
skill folder that the ledger does not list, including a stow symlink from `shared/skills/`. A rerun removes the skills
that a `skills.txt` edit dropped and copies the listed ones again. pstack's OpenCode install runs the same code in
`scripts/skill_installer.py`, with its ledger at `<config>/pstack/installed-skills.txt`.

Before it copies anything, the installer runs the subset check. The check reads every `*.md` file under
`harness/pstack/claude-code` in the same checkout: skills, agents, docs, and `README.md`. It fails when one of those
files names a skill of the plugin that `skills.txt` leaves out, and it lists each name with the file that mentions it. A
name counts only inside backticks, with or without a leading `/`, such as `` `deslop` `` or `` `/deslop` ``.

The check is valid only while pstack and `cursor-team-kit` pin the same ref. The ref agreement rule in The manifest
section keeps the two refs equal. To bump the ref, edit every pinned `cursor/plugins` row together. That run fails on
the subset check until `skills.txt` lists every `cursor-team-kit` skill that the new pstack names. Every pstack row,
`claude` included, pins that ref, so the check covers the pstack that each harness runs.

## Named, not owned

These surfaces belong to the harnesses. Change them where they are.

| Surface | Location | Owner |
| -- | -- | -- |
| Claude marketplace registry | `~/.claude/plugins/known_marketplaces.json` | Claude Code; absolute paths and timestamps, machine-local |
| Codex plugin state | `~/.codex/config.toml` | Codex; unmanaged by this repo, and also holds per-project trust levels |
| `enabledPlugins` entries | `harnesses/claude/settings.json` | written by `claude plugin install`, committed |
| `extraKnownMarketplaces` entries | `harnesses/claude/settings.json` | written by `claude plugin marketplace add --scope user`, committed |
| `superpowers` Codex checkout | `~/.codex/superpowers` | superpowers' own installer; a git clone, unversioned |
| OpenCode skill copy | `<config>/skills/<plugin>/SKILL.md` | written by this installer; a copy, not a stow symlink |
| OpenCode command copy | `<config>/commands/<plugin>.md` | written by this installer; a copy, not a stow symlink |
| Antigravity plugin checkout | `~/.gemini/config/plugins/<plugin>/` | written by `agy plugin install`, machine-local |
| Antigravity import manifest | `~/.gemini/config/import_manifest.json` | Antigravity (`agy`), machine-local |

`claude plugin marketplace add` and `claude plugin install` write `extraKnownMarketplaces` and `enabledPlugins` into
`~/.claude/settings.json`, which is the stow symlink into this repo, so installing a plugin produces a committed diff
here. That is the same write-through-the-symlink behavior `tools/rtk/README.md` records for `rtk init`, and it is why
the manifest can stay declarative for Claude Code while the registry stays machine-local.

## Why there is no uninstall

Every plugin here is a default. Removing one is a deliberate act done through the harness's own CLI (for example,
`agy plugin uninstall <plugin>` for Antigravity), followed by dropping its manifest row. OpenCode has no CLI for it, so
there the deliberate act is deleting `<config>/skills/<plugin>/` and `<config>/commands/<plugin>.md`, then dropping the
row. To remove one skill of a subset plugin, drop its name from `skills.txt` and rerun `make install-plugins`.

## Test seams

`scripts/install-plugins.sh` reads two environment variables so its tests never touch a harness CLI: `PLUGIN_MANIFEST`
overrides the manifest path, and `PLUGIN_INSTALLER` overrides the per-row installer. Production runs set neither.

`scripts/install-plugin.sh` reads `PLUGIN_CACHE_DIR` so its OpenCode cases clone into a temporary directory instead of
`.cache/plugins`, and `PLUGIN_ADAPTER_DIR` so its adapted and subset cases read fixture adapters and `skills.txt` files
instead of `plugins/`. Production runs set neither. Subset cases set `HOME` and unset `XDG_CONFIG_HOME`, so every skills
directory lands in a temporary directory.
