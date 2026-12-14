#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
script="$repo_root/tools/beads/setup-beads.sh"
test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
failures=0

pass() { echo "ok: $1"; }
fail() {
  echo "FAIL: $1" >&2
  failures=$((failures + 1))
}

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

new_case bad-mode
run_setup --bogus
status=$?
if [ "$status" -eq 2 ]; then
  pass "unknown mode exits 2"
else
  fail "unknown mode exits 2 (exit $status)"
fi

if [ "$failures" -ne 0 ]; then
  echo "$failures failure(s)"
  exit 1
fi
echo "all setup-beads cases passed"
