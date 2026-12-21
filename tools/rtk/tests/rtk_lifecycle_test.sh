#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
failures=0
case_number=0
invocation=0

pass() { echo "ok: $1"; }
fail() {
  echo "FAIL: $1"
  failures=$((failures + 1))
}

mkdir -p "$test_root/bin"
cat >"$test_root/bin/rtk" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
if [ "${PROBE_FAIL:-0}" != 0 ]; then
  exit "$PROBE_FAIL"
fi
case "$*" in
  *--agent\ antigravity*--uninstall*)
    rm -rf "$HOME/.gemini/config/plugins/rtk"
    ;;
  *--agent\ antigravity*)
    mkdir -p "$HOME/.gemini/config/plugins/rtk"
    printf '{}\n' > "$HOME/.gemini/config/plugins/rtk/hooks.json"
    ;;
  *--opencode*)
    mkdir -p "$HOME/.config/opencode/plugins"
    printf 'plugin\n' > "$HOME/.config/opencode/plugins/rtk.ts"
    ;;
  *--uninstall*)
    cp "$HOME/.claude/settings.json" "$HOME/.claude/settings.json.bak"
    rm -f "$HOME/.config/opencode/plugins/rtk.ts"
    ;;
  *) cp "$HOME/.claude/settings.json" "$HOME/.claude/settings.json.bak" ;;
esac
SH
cat >"$test_root/bin/date" <<'SH'
#!/bin/sh
printf '%s\n' "$PROBE_STAMP"
SH
cat >"$test_root/bin/brew" <<'SH'
#!/bin/sh
[ "$*" = "list --versions rtk" ] && exit 1
printf 'unexpected\n' > "$PROBE_UNEXPECTED"
exit 99
SH
chmod +x "$test_root/bin/rtk" "$test_root/bin/date" "$test_root/bin/brew"

new_case() {
  case_number=$((case_number + 1))
  work="$test_root/case-$case_number"
  case_home="$work/home"
  output="$work/output"
  probe_fail=0
  mkdir -p "$case_home/.claude" "$work/unrelated-claude" "$work/unrelated-opencode"
  printf '{"hooks":{}}\n' >"$case_home/.claude/settings.json"
  printf 'CLAUDE SENTINEL\n' >"$work/unrelated-claude/settings.json"
  printf 'OPENCODE SENTINEL\n' >"$work/unrelated-opencode/opencode.json"
}

run_make() {
  invocation=$((invocation + 1))
  HOME="$case_home" PATH="$test_root/bin:$PATH" PROBE_FAIL="$probe_fail" \
    PROBE_STAMP="20260930T1200$(printf '%02d' "$invocation")Z" \
    PROBE_UNEXPECTED="$work/unexpected" \
    make -C "$repo_root" "$@" \
    "TARGET_claude=$work/unrelated-claude" "TARGET_opencode=$work/unrelated-opencode" \
    >"$output" 2>&1
}

new_case
if run_make setup-rtk &&
  [ -f "$case_home/.gemini/config/plugins/rtk/hooks.json" ] &&
  run_make teardown-rtk &&
  [ ! -e "$case_home/.gemini/config/plugins/rtk/hooks.json" ] &&
  run_make setup-rtk &&
  [ -f "$case_home/.gemini/config/plugins/rtk/hooks.json" ]; then
  pass "setup-teardown-setup manages the rtk integrations"
else
  fail "setup-teardown-setup manages the rtk integrations"
fi

new_case
probe_fail=23
if ! run_make setup-rtk && [ ! -e "$case_home/.gemini/config/plugins/rtk" ]; then
  pass "failed rtk setup fails the target"
else
  fail "failed rtk setup fails the target"
fi

new_case
if run_make setup-rtk && [ ! -e "$case_home/.codex" ] &&
  [ "$(cat "$work/unrelated-claude/settings.json")" = 'CLAUDE SENTINEL' ] &&
  [ "$(cat "$work/unrelated-opencode/opencode.json")" = 'OPENCODE SENTINEL' ] &&
  [ -f "$case_home/.config/opencode/plugins/rtk.ts" ] &&
  [ -f "$case_home/.gemini/config/plugins/rtk/hooks.json" ]; then
  pass "setup-rtk leaves Codex and unrelated sentinels unchanged"
else
  fail "setup-rtk leaves Codex and unrelated sentinels unchanged"
fi

new_case
mkdir -p "$case_home/.codex"
ln -s ../agents-dotfiles/tools/rtk/codex/hooks.json "$case_home/.codex/hooks.json"
if ! run_make setup-rtk &&
  grep -q 'tools/rtk/README.md' "$output" &&
  [ "$(readlink "$case_home/.codex/hooks.json")" = ../agents-dotfiles/tools/rtk/codex/hooks.json ] &&
  [ ! -e "$case_home/.gemini/config/plugins/rtk" ]; then
  pass "setup-rtk refuses a Codex hooks link into the removed tools/rtk/codex and names the README"
else
  fail "setup-rtk refuses a Codex hooks link into the removed tools/rtk/codex and names the README"
fi

new_case
mkdir -p "$case_home/.codex"
ln -s ../agents-dotfiles/harnesses/codex/hooks.json "$case_home/.codex/hooks.json"
if run_make setup-rtk && [ -f "$case_home/.gemini/config/plugins/rtk/hooks.json" ]; then
  pass "setup-rtk accepts a Codex hooks link into harnesses/codex"
else
  fail "setup-rtk accepts a Codex hooks link into harnesses/codex"
fi

if [ "$failures" -ne 0 ]; then
  echo "$failures failure(s)"
  exit 1
fi
echo "all rtk lifecycle cases passed"
