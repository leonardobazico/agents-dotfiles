#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
script="$repo_root/scripts/install-plugins.sh"
# shellcheck source=scripts/tests/support.sh
source "$repo_root/scripts/tests/support.sh"
case_number=0

# A stub installer records the arguments of every row acted on, so the manifest
# can be asserted without touching a harness CLI.
new_case() {
  case_number=$((case_number + 1))
  work="$test_root/case-$case_number"
  mkdir -p "$work"
  manifest="$work/manifest.tsv"
  log="$work/installer.log"
  installer="$work/install-plugin.sh"
  : >"$log"
  cat >"$installer" <<SH
#!/bin/sh
printf '%s\n' "\$*" >> "$log"
exit "\${INSTALLER_EXIT:-0}"
SH
  chmod +x "$installer"
}

run_script() { PLUGIN_MANIFEST="$manifest" PLUGIN_INSTALLER="$installer" "$script" 2>&1; }

new_case
{
  printf '# plugin\tharness\tsource\tinstall\n'
  printf 'i-have-adhd\tclaude\tayghri/i-have-adhd\tauto\n'
  printf '\n'
  printf 'i-have-adhd\tcodex\tayghri/i-have-adhd@main\tauto\n'
} >"$manifest"
if out="$(run_script)" &&
  grep -qx 'claude i-have-adhd ayghri/i-have-adhd' "$log" &&
  grep -qx 'codex i-have-adhd ayghri/i-have-adhd@main' "$log" &&
  [ "$(wc -l <"$log")" -eq 2 ]; then
  pass "auto rows are installed as harness, plugin, source, skipping comments and blanks"
else
  fail "auto rows are installed as harness, plugin, source (got: $out; log: $(cat "$log"))"
fi

new_case
printf 'superpowers\tclaude\tclaude-plugins-official\tmanual\n' >"$manifest"
printf 'i-have-adhd\topencode\t-\tskip\n' >>"$manifest"
if out="$(run_script)" && [ ! -s "$log" ]; then
  pass "manual and skip rows are recorded without being installed"
else
  fail "manual and skip rows are recorded without being installed (got: $out)"
fi

new_case
printf 'i-have-adhd\tclaude\tauto\n' >"$manifest"
if ! out="$(run_script)" && printf '%s' "$out" | grep -q 'manifest.tsv:1' &&
  printf '%s' "$out" | grep -q '4 tab-separated columns' && [ ! -s "$log" ]; then
  pass "a three-column row fails naming the file and line"
else
  fail "a three-column row fails naming the file and line (got: $out)"
fi

new_case
printf 'i-have-adhd claude ayghri/i-have-adhd auto\n' >"$manifest"
if ! out="$(run_script)" && printf '%s' "$out" | grep -q 'manifest.tsv:1' && [ ! -s "$log" ]; then
  pass "a space-separated row fails instead of installing nothing quietly"
else
  fail "a space-separated row fails instead of installing nothing quietly (got: $out)"
fi

new_case
printf 'i-have-adhd\tclaude\tayghri/i-have-adhd\tatuo\n' >"$manifest"
if ! out="$(run_script)" && printf '%s' "$out" | grep -q 'atuo' && [ ! -s "$log" ]; then
  pass "an unknown install value fails naming the value"
else
  fail "an unknown install value fails naming the value (got: $out)"
fi

new_case
printf 'i-have-adhd\tclaude\tayghri/i-have-adhd\tauto\n' >"$manifest"
printf 'i-have-adhd\tcodex\tayghri/i-have-adhd@main\tauto\n' >>"$manifest"
if INSTALLER_EXIT=1 PLUGIN_MANIFEST="$manifest" PLUGIN_INSTALLER="$installer" "$script" >/dev/null 2>&1; then
  fail "a failing row fails the run"
else
  if [ "$(wc -l <"$log")" -eq 2 ]; then
    pass "a failing row fails the run after every other row is attempted"
  else
    fail "a failing row stops later rows (log: $(cat "$log"))"
  fi
fi

new_case
if ! out="$(PLUGIN_MANIFEST="$work/absent.tsv" PLUGIN_INSTALLER="$installer" "$script" 2>&1)" && printf '%s' "$out" | grep -q 'absent.tsv'; then
  pass "a missing manifest fails naming the path"
else
  fail "a missing manifest fails naming the path (got: $out)"
fi

new_case
if PLUGIN_INSTALLER="$installer" "$script" >/dev/null 2>&1 &&
  grep -qx 'claude i-have-adhd ayghri/i-have-adhd' "$log" &&
  grep -qx 'codex i-have-adhd ayghri/i-have-adhd@main' "$log" &&
  grep -qx 'agy i-have-adhd ayghri/i-have-adhd' "$log" &&
  grep -qx 'agy superpowers obra/superpowers' "$log"; then
  pass "the committed manifest resolves by default and dispatches auto rows"
else
  fail "the committed manifest resolves by default (log: $(cat "$log"))"
fi

new_case
printf 'pstack\tcodex\tcursor/plugins@aaa\tauto\n' >"$manifest"
printf 'cursor-team-kit\tcodex\tcursor/plugins@bbb\tauto\n' >>"$manifest"
if ! out="$(run_script)" && printf '%s' "$out" | grep -qF 'manifest.tsv:2: cursor/plugins pinned to bbb, but line 1 pins aaa' &&
  [ ! -s "$log" ]; then
  pass "auto rows pinning one repo to different refs fail naming both before installing"
else
  fail "auto rows pinning one repo to different refs fail naming both before installing (got: $out; log: $(cat "$log"))"
fi

new_case
printf 'pstack\tcodex\tcursor/plugins@aaa\tauto\n' >"$manifest"
printf 'cursor-team-kit\tcodex\tcursor/plugins@aaa\tauto\n' >>"$manifest"
printf 'pstack\tclaude\tcursor/plugins\tauto\n' >>"$manifest"
if out="$(run_script)" && [ "$(wc -l <"$log")" -eq 3 ]; then
  pass "auto rows pinning one repo to one ref install, and an unpinned row is exempt"
else
  fail "auto rows pinning one repo to one ref install, and an unpinned row is exempt (got: $out; log: $(cat "$log"))"
fi

new_case
printf 'i-have-adhd\tcodex\tayghri/i-have-adhd@main\tauto\n' >"$manifest"
printf 'i-have-adhd\topencode\tayghri/i-have-adhd@v0.5.0\tauto\n' >>"$manifest"
if out="$(run_script)" && [ "$(wc -l <"$log")" -eq 2 ]; then
  pass "one plugin may pin its repo to a different ref per harness"
else
  fail "one plugin may pin its repo to a different ref per harness (got: $out; log: $(cat "$log"))"
fi

new_case
printf 'pstack\tcodex\tcursor/plugins@aaa\tauto\n' >"$manifest"
printf 'cursor-team-kit\tagy\tcursor/plugins@bbb\tmanual\n' >>"$manifest"
if out="$(run_script)" && [ "$(wc -l <"$log")" -eq 1 ]; then
  pass "a manual row pinning another ref is left out of the ref agreement check"
else
  fail "a manual row pinning another ref is left out of the ref agreement check (got: $out; log: $(cat "$log"))"
fi

# The loop reads the manifest on stdin. An installer that reads stdin would
# consume the remaining rows, so every row must be attempted regardless.
new_case
printf 'one\tclaude\towner/one\tauto\n' >"$manifest"
printf 'two\tcodex\towner/two\tauto\n' >>"$manifest"
printf 'three\tclaude\towner/three\tauto\n' >>"$manifest"
cat >"$installer" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$INSTALLER_LOG"
cat > /dev/null
SH
chmod +x "$installer"
INSTALLER_LOG="$log" run_script >/dev/null
if [ "$(wc -l <"$log")" -eq 3 ]; then
  pass "an installer that reads stdin does not swallow the remaining rows"
else
  fail "an installer that reads stdin does not swallow the remaining rows (log: $(cat "$log"))"
fi

report_results install-plugins
