#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
script="$repo_root/tools/beads/join-private-store.sh"
# shellcheck source=scripts/tests/support.sh
source "$repo_root/scripts/tests/support.sh"

remote_url="git@example.com:someone/beads.git"
joined_log="init --stealth --skip-hooks --skip-agents
dolt remote add private $remote_url
dolt pull --remote private"

run_join() {
  local case_name="$1" answer="$2"
  shift 2
  case_dir="$test_root/$case_name"
  bin="$case_dir/bin"
  mkdir -p "$bin" "$case_dir/repo"
  git init -q "$case_dir/repo"
  cat >"$bin/bd" <<SH
#!/bin/sh
printf '%s\n' "\$*" >> "$case_dir/bd.log"
[ "\$1" = init ] && mkdir -p .beads
[ "\$1" = config ] && echo '{"value": "stub"}'
exit 0
SH
  chmod +x "$bin/bd"
  (cd "$case_dir/repo" && env PATH="$bin:$PATH" "$@" "$script" <<<"$answer") >"$case_dir/out" 2>&1
}

bd_log() { cat "$case_dir/bd.log" 2>/dev/null; }

joined_with_native_memory_off() {
  [ "$(bd_log | head -3)" = "$joined_log" ] &&
    grep -q '"autoMemoryEnabled": false' "$case_dir/repo/.claude/settings.local.json"
}

if run_join from-env "" BEADS_PRIVATE_REMOTE="$remote_url" && joined_with_native_memory_off; then
  pass "joins with the remote from BEADS_PRIVATE_REMOTE"
else
  fail "joins with the remote from BEADS_PRIVATE_REMOTE"
  cat "$case_dir/out" >&2
fi

if run_join prompted "$remote_url" BEADS_PRIVATE_REMOTE= && joined_with_native_memory_off &&
  grep -q 'Private beads remote' "$case_dir/out"; then
  pass "asks for the remote when BEADS_PRIVATE_REMOTE is unset"
else
  fail "asks for the remote when BEADS_PRIVATE_REMOTE is unset"
  cat "$case_dir/out" >&2
fi

case_dir="$test_root/existing"
mkdir -p "$case_dir/repo/.beads"
if run_join existing "$remote_url" BEADS_PRIVATE_REMOTE=; then
  fail "refuses when a beads store already exists (exit 0)"
elif [ -z "$(bd_log)" ] && grep -q 'already has a beads store' "$case_dir/out"; then
  pass "refuses when a beads store already exists"
else
  fail "refuses when a beads store already exists (bd ran or wrong message)"
fi

for refused in empty:"" dash:"--upload-pack=x"; do
  name="${refused%%:*}"
  answer="${refused#*:}"
  if run_join "$name" "$answer" BEADS_PRIVATE_REMOTE=; then
    fail "refuses the $name remote (exit 0)"
  elif [ -z "$(bd_log)" ]; then
    pass "refuses the $name remote"
  else
    fail "refuses the $name remote (bd ran)"
  fi
done

report_results join-private-store
