#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
plugin="$repo_root/tools/usage/antigravity-plugin"
setup="$repo_root/tools/usage/setup-usage.sh"
test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
failures=0

pass() { echo "ok: $1"; }
fail() {
  echo "FAIL: $1"
  failures=$((failures + 1))
}

mkdir -p "$test_root/stub-bin" "$test_root/home"
cat >"$test_root/stub-bin/agy" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >>"$AGY_CALLS"
SH
chmod +x "$test_root/stub-bin/agy"
system_path="/usr/bin:/bin"

if HOME="$test_root/home" AGY_CALLS="$test_root/calls" PATH="$test_root/stub-bin:$system_path" \
  "$setup" >"$test_root/out" 2>&1 &&
  [ "$(cat "$test_root/calls")" = "plugin install $plugin" ]; then
  pass "setup-usage installs the plugin by its absolute path"
else
  fail "setup-usage did not call agy plugin install $plugin: $(cat "$test_root/out" "$test_root/calls" 2>/dev/null)"
fi

rm -f "$test_root/calls"
if HOME="$test_root/home" AGY_CALLS="$test_root/calls" PATH="$test_root/stub-bin:$PATH" \
  make -C "$repo_root" setup-usage >"$test_root/out" 2>&1 &&
  [ "$(cat "$test_root/calls")" = "plugin install $plugin" ]; then
  pass "make setup-usage runs setup-usage.sh"
else
  fail "make setup-usage did not install the plugin: $(cat "$test_root/out")"
fi

if HOME="$test_root/home" PATH="$system_path" "$setup" >"$test_root/out" 2>&1 &&
  grep -q "^setup-usage: agy not found on PATH; skipping" "$test_root/out"; then
  pass "setup-usage without agy exits 0 with a skip line"
else
  fail "setup-usage without agy: $(cat "$test_root/out")"
fi

if command -v agy >/dev/null 2>&1; then
  if HOME="$test_root/home" agy plugin validate "$plugin" --strict >"$test_root/out" 2>&1; then
    pass "agy plugin validate --strict accepts the plugin"
  else
    fail "agy plugin validate --strict: $(cat "$test_root/out")"
  fi
else
  echo "skip: agy not on PATH; plugin validation not run"
fi

exit $((failures > 0))
