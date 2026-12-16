# shellcheck shell=bash
# Sourced by shell tests, not run on its own.

test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
failures=0

pass() { echo "ok: $1"; }
fail() {
  echo "FAIL: $1" >&2
  failures=$((failures + 1))
}

report_results() {
  if [ "$failures" -ne 0 ]; then
    echo "$failures failure(s)"
    exit 1
  fi
  echo "all $1 cases passed"
}
