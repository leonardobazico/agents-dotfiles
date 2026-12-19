#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
script="$repo_root/scripts/install-plugin.sh"
# shellcheck source=scripts/tests/support.sh
source "$repo_root/scripts/tests/support.sh"
case_number=0

new_case() {
  case_number=$((case_number + 1))
  work="$test_root/case-$case_number"
  bin="$work/bin"
  log="$work/cli.log"
  mkdir -p "$bin"
  : >"$log"
  for cli in claude codex agy; do
    cat >"$bin/$cli" <<SH
#!/bin/sh
printf '%s %s\n' "$cli" "\$*" >> "$log"
case "\$*" in
*"marketplace list --json"*) printf '%s\n' "\${MARKETPLACE_LIST_JSON:-[]}" ; exit 0 ;;
*"marketplace list"*) printf '%s\n' "\${MARKETPLACE_LIST_OUTPUT:-}" ; exit 0 ;;
*"plugin list"*) printf '%s\n' "\${PLUGIN_LIST_OUTPUT:-}" ; exit "\${PLUGIN_LIST_EXIT:-0}" ;;
*"marketplace add"*) exit "\${MARKETPLACE_ADD_EXIT:-0}" ;;
*"plugin add"* | *"plugin install"*) exit "\${PLUGIN_INSTALL_EXIT:-0}" ;;
esac
exit 0
SH
    chmod +x "$bin/$cli"
  done
}

new_case
if PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd >"$work/out" 2>&1 &&
  grep -q '^claude plugin marketplace add ayghri/i-have-adhd --scope user$' "$log" &&
  grep -q '^claude plugin install i-have-adhd@i-have-adhd --scope user --yes$' "$log"; then
  pass "claude gets marketplace add then install with the derived selector"
else
  fail "claude gets marketplace add then install with the derived selector"
  cat "$work/out" "$log"
fi

claude_listing() {
  local name="$1" repo="$2" ref="${3:-}" ref_field=""
  [ -z "$ref" ] || ref_field="$(printf ', "ref": "%s"' "$ref")"
  printf '[{"name": "%s", "source": "github", "repo": "%s"%s, "installLocation": "/x"}]\n' "$name" "$repo" "$ref_field"
}

claude_marketplace_steps() {
  grep -E '^claude plugin (marketplace (add|remove)|install) ' "$log"
}

new_case
if MARKETPLACE_LIST_JSON="$(claude_listing cursor-plugins cursor/plugins)" \
PATH="$bin:$PATH" "$script" claude pstack cursor/plugins >"$work/out" 2>&1 &&
  grep -q '^claude plugin install pstack@cursor-plugins --scope user --yes$' "$log"; then
  pass "claude uses the marketplace name its listing shows for the source repo"
else
  fail "claude uses the marketplace name its listing shows for the source repo"
  cat "$work/out" "$log"
fi

new_case
if PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd@v0.5.0 >"$work/out" 2>&1 &&
  [ "$(claude_marketplace_steps)" = "claude plugin marketplace add ayghri/i-have-adhd#v0.5.0 --scope user
claude plugin install i-have-adhd@i-have-adhd --scope user --yes" ]; then
  pass "a pinned claude row with no marketplace adds owner/repo#ref and removes nothing"
else
  fail "a pinned claude row with no marketplace adds owner/repo#ref and removes nothing"
  cat "$work/out" "$log"
fi

new_case
if MARKETPLACE_LIST_JSON="$(claude_listing cursor-plugins cursor/plugins abc123)" \
PATH="$bin:$PATH" "$script" claude pstack cursor/plugins@abc123 >"$work/out" 2>&1 &&
  [ "$(claude_marketplace_steps)" = "claude plugin marketplace add cursor/plugins#abc123 --scope user
claude plugin install pstack@cursor-plugins --scope user --yes" ]; then
  pass "a pinned claude row whose marketplace has that ref removes nothing"
else
  fail "a pinned claude row whose marketplace has that ref removes nothing"
  cat "$work/out" "$log"
fi

for listed_ref in old999 ""; do
  new_case
  if MARKETPLACE_LIST_JSON="$(claude_listing cursor-plugins cursor/plugins "$listed_ref")" \
  PATH="$bin:$PATH" "$script" claude pstack cursor/plugins@abc123 >"$work/out" 2>&1 &&
    [ "$(claude_marketplace_steps)" = "claude plugin marketplace remove cursor-plugins --scope user
claude plugin marketplace add cursor/plugins#abc123 --scope user
claude plugin install pstack@cursor-plugins --scope user --yes" ] &&
    grep -q "cursor-plugins.*${listed_ref:-unpinned}.*abc123" "$work/out"; then
    pass "a claude marketplace at ref '${listed_ref:-unpinned}' is removed, re-added at the pinned ref, and named on stderr"
  else
    fail "a claude marketplace at ref '${listed_ref:-unpinned}' is removed, re-added at the pinned ref, and named on stderr"
    cat "$work/out" "$log"
  fi
done

new_case
if MARKETPLACE_LIST_JSON="$(claude_listing i-have-adhd ayghri/i-have-adhd v0.5.0)" \
PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd >"$work/out" 2>&1 &&
  [ "$(claude_marketplace_steps)" = "claude plugin marketplace add ayghri/i-have-adhd --scope user
claude plugin install i-have-adhd@i-have-adhd --scope user --yes" ]; then
  pass "an unpinned claude row leaves a pinned marketplace in place"
else
  fail "an unpinned claude row leaves a pinned marketplace in place"
  cat "$work/out" "$log"
fi

new_case
if MARKETPLACE_ADD_EXIT=1 MARKETPLACE_LIST_JSON="$(claude_listing cursor-plugins cursor/plugins abc123)" \
PATH="$bin:$PATH" "$script" claude pstack cursor/plugins@abc123 >"$work/out" 2>&1 &&
  grep -q '^claude plugin install pstack@cursor-plugins --scope user --yes$' "$log"; then
  pass "a failed pinned add is accepted when the listing shows the repo at the pinned ref"
else
  fail "a failed pinned add is accepted when the listing shows the repo at the pinned ref"
  cat "$work/out" "$log"
fi

new_case
if MARKETPLACE_ADD_EXIT=1 MARKETPLACE_LIST_JSON="$(claude_listing cursor-plugins cursor/plugins old999)" \
PATH="$bin:$PATH" "$script" claude pstack cursor/plugins@abc123 >"$work/out" 2>&1 ||
  grep -q 'plugin install' "$log"; then
  fail "a failed pinned add fails the run when the listing shows another ref"
  cat "$work/out" "$log"
else
  pass "a failed pinned add fails the run when the listing shows another ref"
fi

new_case
if PATH="$bin:$PATH" "$script" codex i-have-adhd ayghri/i-have-adhd@main >"$work/out" 2>&1 &&
  grep -q '^codex plugin marketplace add ayghri/i-have-adhd@main$' "$log" &&
  grep -q '^codex plugin add i-have-adhd@i-have-adhd$' "$log"; then
  pass "codex gets the source verbatim and a selector with the ref stripped"
else
  fail "codex gets the source verbatim and a selector with the ref stripped"
  cat "$work/out" "$log"
fi

new_case
if ! out="$(PATH="$bin:$PATH" "$script" gemini i-have-adhd ayghri/i-have-adhd 2>&1)" && printf '%s' "$out" | grep -q gemini && [ ! -s "$log" ]; then
  pass "an unsupported harness fails naming it and runs no command"
else
  fail "an unsupported harness fails naming it and runs no command (got: $out)"
fi

for bad_source in not-a-repo owner/ a/b/c https://github.com/owner/repo.git /etc/passwd; do
  new_case
  if ! out="$(PATH="$bin:$PATH" "$script" claude someplug "$bad_source" 2>&1)" && printf '%s' "$out" | grep -qF "$bad_source" && [ ! -s "$log" ]; then
    pass "source '$bad_source' fails naming the source"
  else
    fail "source '$bad_source' fails naming the source (got: $out)"
  fi
done

make_bin_with_only() {
  local dir="$1" tool
  shift
  mkdir -p "$dir"
  for tool in "$@"; do
    ln -sf "$(command -v "$tool")" "$dir/$tool" 2>/dev/null || true
  done
}

verify_missing_cli_fails() {
  local harness="$1" plugin="$2" source="$3" empty_bin out
  new_case
  empty_bin="$work/empty-bin"
  make_bin_with_only "$empty_bin" env bash sh grep awk
  if ! out="$(PATH="$empty_bin" "$script" "$harness" "$plugin" "$source" 2>&1)" && printf '%s' "$out" | grep -q "$harness" &&
    printf '%s' "$out" | grep -q 'install-dependencies'; then
    pass "a missing $harness CLI fails naming it and the setup target"
  else
    fail "a missing $harness CLI fails naming it and the setup target (got: $out)"
  fi
}

verify_missing_cli_fails codex i-have-adhd ayghri/i-have-adhd@main

new_case
if MARKETPLACE_ADD_EXIT=1 MARKETPLACE_LIST_JSON="$(claude_listing i-have-adhd ayghri/i-have-adhd)" \
PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd >"$work/out" 2>&1 &&
  grep -q '^claude plugin install i-have-adhd@i-have-adhd --scope user --yes$' "$log"; then
  pass "a failed marketplace add is accepted when the listing shows it present"
else
  fail "a failed marketplace add is accepted when the listing shows it present"
  cat "$work/out" "$log"
fi

new_case
if MARKETPLACE_ADD_EXIT=1 MARKETPLACE_LIST_JSON='[]' \
  PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd >/dev/null 2>&1; then
  fail "a failed marketplace add absent from the listing fails the run"
else
  pass "a failed marketplace add absent from the listing fails the run"
fi

new_case
if PLUGIN_INSTALL_EXIT=1 PLUGIN_LIST_OUTPUT='i-have-adhd@i-have-adhd  installed  0.3.0  src' \
  PATH="$bin:$PATH" "$script" codex i-have-adhd ayghri/i-have-adhd@main >/dev/null 2>&1; then
  pass "a failed codex install is accepted when the listing shows it installed"
else
  fail "a failed codex install is accepted when the listing shows it installed"
  cat "$log"
fi

new_case
if PLUGIN_INSTALL_EXIT=1 PLUGIN_LIST_OUTPUT='i-have-adhd@i-have-adhd  not installed  0.3.0  src' \
  PATH="$bin:$PATH" "$script" codex i-have-adhd ayghri/i-have-adhd@main >/dev/null 2>&1; then
  fail "a failed codex install listed as not installed fails the run"
else
  pass "a failed codex install listed as not installed fails the run"
fi

new_case
if PLUGIN_INSTALL_EXIT=1 PLUGIN_LIST_OUTPUT='' \
  PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd >/dev/null 2>&1; then
  fail "a failed claude install absent from the listing fails the run"
else
  pass "a failed claude install absent from the listing fails the run"
fi

new_case
if PLUGIN_INSTALL_EXIT=1 PLUGIN_LIST_OUTPUT='  > i-have-adhd@i-have-adhd' \
  PATH="$bin:$PATH" "$script" claude adhd ayghri/i-have-adhd >/dev/null 2>&1; then
  fail "a failed claude install is not accepted on a substring match of another plugin"
else
  pass "a failed claude install is not accepted on a substring match of another plugin"
fi

new_case
if PLUGIN_INSTALL_EXIT=1 PLUGIN_LIST_OUTPUT='  > i-have-adhd@i-have-adhd' \
  PATH="$bin:$PATH" "$script" claude i-have-adhd ayghri/i-have-adhd >/dev/null 2>&1; then
  pass "a failed claude install is accepted when the listing shows that selector"
else
  fail "a failed claude install is accepted when the listing shows that selector"
fi

new_case
if MARKETPLACE_ADD_EXIT=1 MARKETPLACE_LIST_OUTPUT="$(printf 'MARKETPLACE\tROOT\ni-have-adhd\t/tmp/x')" \
PATH="$bin:$PATH" "$script" codex i-have-adhd ayghri/i-have-adhd@main >"$work/out" 2>&1 &&
  grep -q '^codex plugin add i-have-adhd@i-have-adhd$' "$log"; then
  pass "a failed codex marketplace add is accepted when the listing shows the marketplace"
else
  fail "a failed codex marketplace add is accepted when the listing shows the marketplace"
  cat "$work/out" "$log"
fi

new_case
if MARKETPLACE_ADD_EXIT=1 MARKETPLACE_LIST_OUTPUT='MARKETPLACE	ROOT' \
  PATH="$bin:$PATH" "$script" codex i-have-adhd ayghri/i-have-adhd@main >/dev/null 2>&1; then
  fail "a codex listing holding only its header is not a present marketplace"
else
  pass "a codex listing holding only its header is not a present marketplace"
fi

write_stub_git() {
  cat >"$bin/git" <<SH
#!/bin/sh
printf 'git %s\n' "\$*" >> "$log"
if [ "\$1" = clone ]; then
  [ "\${CLONE_EXIT:-0}" -eq 0 ] || exit "\${CLONE_EXIT}"
  for dest; do :; done
  mkdir -p "\$dest/.git" && cp -R "$fixture/." "\$dest/"
  exit 0
fi
if [ "\$1" = -C ]; then
  [ "\${GIT_C_EXIT:-0}" -eq 0 ] || exit "\${GIT_C_EXIT}"
  cp -R "$fixture/." "\$2/"
  exit 0
fi
exit 0
SH
  chmod +x "$bin/git"
}

new_opencode_case() {
  new_case
  fixture="$work/fixture"
  cache="$work/cache"
  home="$work/home"
  mkdir -p "$fixture/skills/i-have-adhd" "$fixture/.opencode/command" "$home"
  printf 'ruleset %s\n' "$case_number" >"$fixture/skills/i-have-adhd/SKILL.md"
  printf 'command %s\n' "$case_number" >"$fixture/.opencode/command/i-have-adhd.md"
  write_stub_git
}

run_opencode() {
  env PATH="${OPENCODE_PATH:-$bin:$PATH}" HOME="$home" PLUGIN_CACHE_DIR="$cache" \
    "$script" opencode i-have-adhd "${1:-ayghri/i-have-adhd@v0.4.1}" >"$work/out" 2>&1
}

skill_dest() { printf '%s' "$home/.config/opencode/skills/i-have-adhd/SKILL.md"; }
command_dest() { printf '%s' "$home/.config/opencode/commands/i-have-adhd.md"; }

new_opencode_case
if run_opencode &&
  grep -q '^git clone --quiet https://github.com/ayghri/i-have-adhd ' "$log" &&
  grep -q 'checkout --quiet --force v0.4.1$' "$log" &&
  [ "$(cat "$(skill_dest)")" = "ruleset $case_number" ] &&
  [ "$(cat "$(command_dest)")" = "command $case_number" ]; then
  pass "opencode clones the pinned source and copies the skill and command"
else
  fail "opencode clones the pinned source and copies the skill and command"
  cat "$work/out" "$log"
fi

new_opencode_case
mkdir -p "$cache/i-have-adhd/.git"
if run_opencode &&
  ! grep -q '^git clone' "$log" &&
  grep -q 'fetch' "$log" &&
  [ "$(cat "$(skill_dest)")" = "ruleset $case_number" ]; then
  pass "an existing checkout is fetched and reset rather than cloned"
else
  fail "an existing checkout is fetched and reset rather than cloned"
  cat "$work/out" "$log"
fi

new_opencode_case
if XDG_CONFIG_HOME="$work/xdg" run_opencode &&
  [ -f "$work/xdg/opencode/skills/i-have-adhd/SKILL.md" ] &&
  [ -f "$work/xdg/opencode/commands/i-have-adhd.md" ] &&
  [ ! -e "$(skill_dest)" ]; then
  pass "XDG_CONFIG_HOME redirects both destinations"
else
  fail "XDG_CONFIG_HOME redirects both destinations"
  cat "$work/out"
fi

new_opencode_case
if run_opencode &&
  [ ! -e "$home/.config/opencode/.i-have-adhd-always" ] &&
  [ ! -e "$home/.config/opencode/opencode.json" ]; then
  pass "no always-on flag and no opencode.json write"
else
  fail "no always-on flag and no opencode.json write"
  cat "$work/out"
fi

new_opencode_case
out="$(
  CLONE_EXIT=1 run_opencode
  cat "$work/out"
)"
if [ ! -e "$(skill_dest)" ] && printf '%s' "$out" | grep -q clone; then
  pass "a clone failure names the stage and copies nothing"
else
  fail "a clone failure names the stage and copies nothing (got: $out)"
fi

new_opencode_case
mkdir -p "$cache/i-have-adhd/.git"
out="$(
  GIT_C_EXIT=1 run_opencode
  cat "$work/out"
)"
if [ ! -e "$(skill_dest)" ] && printf '%s' "$out" | grep -qE 'fetch|checkout'; then
  pass "a failed update of an existing checkout names the stage and copies nothing"
else
  fail "a failed update of an existing checkout names the stage and copies nothing (got: $out)"
fi

new_opencode_case
gitless_bin="$work/gitless-bin"
make_bin_with_only "$gitless_bin" env bash sh grep awk cp mv mkdir dirname cmp
out="$(
  OPENCODE_PATH="$gitless_bin" run_opencode
  cat "$work/out"
)"
if [ ! -e "$(skill_dest)" ] && printf '%s' "$out" | grep -q git; then
  pass "a missing git fails naming it without falling back to a real git"
else
  fail "a missing git fails naming it without falling back to a real git (got: $out)"
fi

new_opencode_case
rm -f "$fixture/.opencode/command/i-have-adhd.md"
out="$(
  run_opencode
  cat "$work/out"
)"
if [ ! -e "$(command_dest)" ] && printf '%s' "$out" | grep -q 'i-have-adhd.md'; then
  pass "a source file missing from the checkout fails naming it"
else
  fail "a source file missing from the checkout fails naming it (got: $out)"
fi

agy_listing() {
  local name="$1" enabled="$2"
  printf '[\n  {\n    "name": "%s",\n    "enabled": %s,\n    "skills": [\n      "%s"\n    ]\n  }\n]\n' "$name" "$enabled" "$name"
}

new_case
if PLUGIN_LIST_OUTPUT="$(agy_listing superpowers true)" PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1 &&
  [ "$(grep -cx 'agy plugin install https://github.com/obra/superpowers' "$log")" -eq 1 ] &&
  [ "$(grep -cx 'agy plugin list --json' "$log")" -eq 1 ]; then
  pass "agy installs from the GitHub URL and verifies the listing"
else
  fail "agy installs from the GitHub URL and verifies the listing"
  cat "$work/out" "$log"
fi

new_case
if ! out="$(PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers@v7.1.0 2>&1)" &&
  printf '%s' "$out" | grep -qF 'obra/superpowers@v7.1.0' && [ ! -s "$log" ]; then
  pass "agy rejects a pinned ref naming the source and runs no command"
else
  fail "agy rejects a pinned ref naming the source and runs no command (got: $out)"
fi

verify_missing_cli_fails agy superpowers obra/superpowers

new_case
if ! PLUGIN_INSTALL_EXIT=1 PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1 &&
  grep -qF 'install-plugin.sh: agy plugin step failed: agy plugin install https://github.com/obra/superpowers' "$work/out" &&
  ! grep -q 'plugin list' "$log"; then
  pass "a failing agy install fails in the shared format without listing"
else
  fail "a failing agy install fails in the shared format without listing"
  cat "$work/out" "$log"
fi

new_case
if ! PLUGIN_LIST_OUTPUT='[]' PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1 &&
  grep -qF "install-plugin.sh: agy plugin 'superpowers' not found after installing obra/superpowers" "$work/out"; then
  pass "agy fails when the listing omits the plugin"
else
  fail "agy fails when the listing omits the plugin"
  cat "$work/out" "$log"
fi

new_case
if ! PLUGIN_LIST_OUTPUT="$(agy_listing superpowers-extra true)" PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1 &&
  grep -qF "'superpowers'" "$work/out"; then
  pass "agy fails when the listing has only a longer name"
else
  fail "agy fails when the listing has only a longer name"
  cat "$work/out" "$log"
fi

new_case
if ! PLUGIN_LIST_EXIT=1 PLUGIN_LIST_OUTPUT="$(agy_listing superpowers true)" PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1 &&
  grep -qF "'superpowers'" "$work/out"; then
  pass "agy fails when the listing command fails"
else
  fail "agy fails when the listing command fails"
  cat "$work/out" "$log"
fi

new_case
if PLUGIN_LIST_OUTPUT="$(agy_listing superpowers false)" PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1; then
  pass "agy accepts a disabled plugin"
else
  fail "agy accepts a disabled plugin"
  cat "$work/out" "$log"
fi

new_case
if PLUGIN_LIST_OUTPUT='[{"name":"superpowers","enabled":true}]' PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1; then
  pass "agy accepts compact JSON"
else
  fail "agy accepts compact JSON"
  cat "$work/out" "$log"
fi

new_case
if ! PLUGIN_LIST_OUTPUT="$(agy_listing superXpowers true)" PATH="$bin:$PATH" "$script" agy super.powers obra/superpowers >"$work/out" 2>&1; then
  pass "agy compares the plugin name literally"
else
  fail "agy compares the plugin name literally"
  cat "$work/out" "$log"
fi

new_case
if ! PLUGIN_LIST_OUTPUT='[{"name": "other", "skills": ["superpowers"]}]' PATH="$bin:$PATH" "$script" agy superpowers obra/superpowers >"$work/out" 2>&1; then
  pass "agy ignores a skill that shares the plugin name"
else
  fail "agy ignores a skill that shares the plugin name"
  cat "$work/out" "$log"
fi

new_adapted_case() {
  new_case
  fixture="$work/fixture"
  cache="$work/cache"
  home="$work/home"
  adapters="$work/adapters"
  tree="$fixture/harness/pstack/claude-code"
  mkdir -p "$tree/skills/swarm" "$tree/docs/harness" "$adapters/pstack" "$home"
  printf '{"name": "pstack", "version": "1.0.0", "description": "d"}\n' >"$tree/plugin.json"
  printf 'claude adapter\n' >"$tree/docs/harness/claude-code.md"
  printf '%s\n' 'In Claude Code, read [the Claude Code adapter](../../docs/harness/claude-code.md) once per session before you follow this skill. It maps the Cursor names in pstack skills to Claude Code.' >"$tree/skills/swarm/SKILL.md"
  for harness in codex agy opencode; do printf '# %s adapter\n' "$harness" >"$adapters/pstack/$harness.md"; done
  write_stub_git
}

run_adapted() {
  env PATH="$bin:$PATH" HOME="$home" PLUGIN_CACHE_DIR="$cache" PLUGIN_ADAPTER_DIR="$adapters" \
    "$script" "$1" pstack cursor/plugins@abc123 >"$work/out" 2>&1
}

new_adapted_case
if run_adapted codex &&
  grep -q 'checkout --quiet --force abc123$' "$log" &&
  grep -qx "codex plugin marketplace add $cache/adapted/codex" "$log" &&
  grep -qx 'codex plugin add pstack@agents-dotfiles-adapted' "$log" &&
  grep -qF '[the Codex adapter]' "$cache/adapted/codex/pstack/skills/swarm/SKILL.md"; then
  pass "codex installs an adapted plugin from a local marketplace"
else
  fail "codex installs an adapted plugin from a local marketplace"
  cat "$work/out" "$log"
fi

new_adapted_case
if PLUGIN_LIST_OUTPUT='[{"name": "pstack", "enabled": true}]' run_adapted agy &&
  grep -qx "agy plugin install $cache/adapted/agy/pstack" "$log" &&
  [ -f "$cache/adapted/agy/pstack/docs/harness/agy.md" ]; then
  pass "agy installs an adapted plugin from its assembled folder, pinned ref included"
else
  fail "agy installs an adapted plugin from its assembled folder, pinned ref included"
  cat "$work/out" "$log"
fi

new_adapted_case
if run_adapted opencode &&
  grep -qF '[the OpenCode adapter](../../pstack/docs/harness/opencode.md)' "$home/.config/opencode/skills/swarm/SKILL.md" &&
  [ -f "$home/.config/opencode/pstack/docs/harness/opencode.md" ]; then
  pass "opencode copies adapted skills and the pstack folder into its config"
else
  fail "opencode copies adapted skills and the pstack folder into its config"
  cat "$work/out" "$log"
fi

new_adapted_case
rm -rf "$tree"
if ! run_adapted codex && grep -qF 'harness/pstack/claude-code' "$work/out" && ! grep -q '^codex ' "$log"; then
  pass "an adapted plugin without a Claude Code tree fails naming the path"
else
  fail "an adapted plugin without a Claude Code tree fails naming the path"
  cat "$work/out" "$log"
fi

new_subset_case() {
  new_case
  fixture="$work/fixture"
  cache="$work/cache"
  home="$work/home"
  adapters="$work/adapters"
  pstack_skill="$fixture/harness/pstack/claude-code/skills/poteto-mode/SKILL.md"
  mkdir -p "$fixture/cursor-team-kit/skills/deslop" "$fixture/cursor-team-kit/skills/fix-ci" \
    "${pstack_skill%/*}" "$adapters/cursor-team-kit" "$home"
  printf 'deslop\n' >"$fixture/cursor-team-kit/skills/deslop/SKILL.md"
  printf 'fix-ci\n' >"$fixture/cursor-team-kit/skills/fix-ci/SKILL.md"
  cat >"$pstack_skill" <<'MD'
Run `/deslop` before commit.
MD
  printf 'deslop\n' >"$adapters/cursor-team-kit/skills.txt"
  write_stub_git
}

run_subset() {
  env -u XDG_CONFIG_HOME PATH="$bin:$PATH" HOME="$home" PLUGIN_CACHE_DIR="$cache" PLUGIN_ADAPTER_DIR="$adapters" \
    "$script" "$1" cursor-team-kit cursor/plugins@abc123 >"$work/out" 2>&1
}

subset_skills_dir() {
  case "$1" in
  claude) printf '%s' "$home/.claude/skills" ;;
  codex) printf '%s' "$home/.agents/skills" ;;
  agy) printf '%s' "$home/.gemini/config/skills" ;;
  opencode) printf '%s' "$home/.config/opencode/skills" ;;
  esac
}

for harness in claude codex agy opencode; do
  new_subset_case
  skills_dir="$(subset_skills_dir "$harness")"
  if run_subset "$harness" &&
    grep -q 'checkout --quiet --force abc123$' "$log" &&
    [ -f "$skills_dir/deslop/SKILL.md" ] &&
    [ ! -e "$skills_dir/fix-ci" ] &&
    ! grep -qE '^(claude|codex|agy) ' "$log"; then
    pass "$harness copies the listed skills from a pinned checkout without a plugin CLI"
  else
    fail "$harness copies the listed skills from a pinned checkout without a plugin CLI"
    cat "$work/out" "$log"
  fi
done

new_subset_case
cat >"$pstack_skill" <<'MD'
Run `/deslop`, then `fix-ci`.
MD
if ! run_subset claude && grep -q 'fix-ci' "$work/out" && [ ! -e "$home/.claude/skills/deslop" ]; then
  pass "a subset that leaves out a skill pstack names fails naming it and installs nothing"
else
  fail "a subset that leaves out a skill pstack names fails naming it and installs nothing"
  cat "$work/out" "$log"
fi

new_subset_case
printf '# codex adapter\n' >"$adapters/cursor-team-kit/codex.md"
if ! run_subset claude && grep -qF 'skills.txt' "$work/out" && grep -qF 'codex.md' "$work/out" && [ ! -s "$log" ]; then
  pass "a plugin with both skills.txt and an adapter fails naming both before any checkout"
else
  fail "a plugin with both skills.txt and an adapter fails naming both before any checkout"
  cat "$work/out" "$log"
fi

report_results install-plugin
