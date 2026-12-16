#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
script="$repo_root/tools/beads/setup-beads.sh"
# shellcheck source=scripts/tests/support.sh
source "$repo_root/scripts/tests/support.sh"

make_brew_stub() {
  local dir="$1" beads_formula_installed="$2"
  mkdir -p "$dir"
  cat >"$dir/brew" <<SH
#!/bin/sh
printf '%s\n' "\$*" >> "\$BREW_LOG"
[ "\$1" = list ] && exit $beads_formula_installed
exit 0
SH
  chmod +x "$dir/brew"
}

make_bd_stub() {
  local dir="$1"
  mkdir -p "$dir"
  cat >"$dir/bd" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$BD_LOG"
[ "$1" = version ] && echo "bd version 9.9.9 (stub)"
[ "$1" = info ] && exit "${BD_INFO_EXIT:-0}"
exit 0
SH
  chmod +x "$dir/bd"
}

new_case() {
  case_dir="$test_root/$1"
  mkdir -p "$case_dir"
  : >"$case_dir/brew.log"
  : >"$case_dir/bd.log"
  bin="$case_dir/bin"
  mkdir -p "$bin"
}

run_setup() {
  mkdir -p "$case_dir/home" "$case_dir/state"
  HOME="$case_dir/home" XDG_STATE_HOME="$case_dir/state" \
    BREW_LOG="$case_dir/brew.log" BD_LOG="$case_dir/bd.log" PATH="$bin:/usr/bin:/bin" \
    bash "$script" "$@" >"$case_dir/out" 2>&1
}

new_case missing-with-brew
make_brew_stub "$bin" 1
run_setup
status=$?
if [ "$status" -eq 0 ] && grep -qxF "install beads" "$case_dir/brew.log"; then
  pass "bd missing with brew installs beads"
else
  fail "bd missing with brew installs beads (exit $status, log: $(cat "$case_dir/brew.log"))"
fi

new_case missing-without-brew
run_setup
status=$?
if [ "$status" -eq 1 ] &&
  grep -qxF "setup-beads: bd is not installed and homebrew is not available" "$case_dir/out"; then
  pass "bd missing without brew fails with a clear message"
else
  fail "bd missing without brew fails with a clear message (exit $status: $(cat "$case_dir/out"))"
fi

new_case homebrew-managed
make_brew_stub "$bin" 0
make_bd_stub "$bin"
run_setup
status=$?
if [ "$status" -eq 0 ] &&
  grep -qxF "upgrade beads" "$case_dir/brew.log" &&
  grep -qxF "info --whats-new" "$case_dir/bd.log"; then
  pass "homebrew-managed bd is upgraded and reports what is new"
else
  fail "homebrew-managed bd is upgraded and reports what is new (exit $status, brew: $(cat "$case_dir/brew.log"), bd: $(cat "$case_dir/bd.log"))"
fi

new_case whats-new-outside-a-beads-project
make_brew_stub "$bin" 0
make_bd_stub "$bin"
BD_INFO_EXIT=1 run_setup
status=$?
if [ "$status" -eq 0 ] && grep -qxF "upgrade beads" "$case_dir/brew.log"; then
  pass "a failing whats-new report does not fail setup"
else
  fail "a failing whats-new report does not fail setup (exit $status)"
fi

new_case other-source
make_brew_stub "$bin" 1
make_bd_stub "$bin"
run_setup
status=$?
if [ "$status" -eq 0 ] &&
  grep -qxF "setup-beads: leaving $bin/bd (bd version 9.9.9 (stub)) alone" "$case_dir/out" &&
  ! grep -q '^\(install\|upgrade\)' "$case_dir/brew.log"; then
  pass "bd from another source is left alone"
else
  fail "bd from another source is left alone (exit $status: $(cat "$case_dir/out"))"
fi

new_case uninstall
make_brew_stub "$bin" 0
make_bd_stub "$bin"
run_setup --uninstall
status=$?
if [ "$status" -eq 0 ] && [ ! -s "$case_dir/brew.log" ] && [ ! -s "$case_dir/bd.log" ]; then
  pass "--uninstall changes nothing"
else
  fail "--uninstall changes nothing (exit $status)"
fi

new_case uninstall-without-bd
run_setup --uninstall
status=$?
if [ "$status" -eq 0 ]; then
  pass "--uninstall exits 0 when bd is missing"
else
  fail "--uninstall exits 0 when bd is missing (exit $status)"
fi

new_case rerun
make_brew_stub "$bin" 1
run_setup
first=$?
make_bd_stub "$bin"
run_setup
second=$?
if [ "$first" -eq 0 ] && [ "$second" -eq 0 ]; then
  pass "rerun is idempotent"
else
  fail "rerun is idempotent (exits $first, $second)"
fi

new_case restores-codex-memory-key
make_brew_stub "$bin" 0
make_bd_stub "$bin"
codex_config="$case_dir/home/.codex/config.toml"
state_file="$case_dir/state/agents-dotfiles/beads-native-memory.json"
mkdir -p "$(dirname "$codex_config")" "$(dirname "$state_file")"
printf 'model = "x"\n' >"$case_dir/config.before"
printf 'model = "x"\n\n[features]\nmemories = false\n' >"$codex_config"
printf '%s' '{".codex/config.toml": {"features.memories": {"prior": null, "appended": "\n[features]\nmemories = false\n"}}}' \
  >"$state_file"
run_setup
status=$?
if [ "$status" -eq 0 ] && cmp -s "$case_dir/config.before" "$codex_config" && [ ! -e "$state_file" ]; then
  pass "setup restores the codex memory key an older setup changed"
else
  fail "setup restores the codex memory key an older setup changed (exit $status: $(cat "$codex_config"))"
fi

new_case leaves-codex-config-alone
make_brew_stub "$bin" 0
make_bd_stub "$bin"
codex_config="$case_dir/home/.codex/config.toml"
mkdir -p "$(dirname "$codex_config")"
printf 'model = "x"\n\n[features]\nmemories = true\n' >"$codex_config"
cp "$codex_config" "$case_dir/config.before"
run_setup
status=$?
if [ "$status" -eq 0 ] && cmp -s "$case_dir/config.before" "$codex_config"; then
  pass "setup leaves a codex config it never changed alone"
else
  fail "setup leaves a codex config it never changed alone (exit $status: $(cat "$codex_config"))"
fi

new_case bad-mode
run_setup --bogus
status=$?
if [ "$status" -eq 2 ]; then
  pass "unknown mode exits 2"
else
  fail "unknown mode exits 2 (exit $status)"
fi

report_results setup-beads
