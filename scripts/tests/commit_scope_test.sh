#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
checker="$repo_root/scripts/check-commit-scope.sh"
test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
failures=0

pass() { printf 'ok: %s\n' "$1"; }
fail() {
  printf 'FAIL: %s\n' "$1" >&2
  failures=$((failures + 1))
}

expect_pass() {
  local name="$1" message="$2"
  printf '%s' "$message" >"$test_root/message"
  if "$checker" "$test_root/message" >"$test_root/output" 2>&1; then
    pass "$name"
  else
    fail "$name"
    cat "$test_root/output" >&2
  fi
}

expect_reject() {
  local name="$1" message="$2"
  printf '%s' "$message" >"$test_root/message"
  if "$checker" "$test_root/message" >"$test_root/output" 2>&1; then
    fail "$name"
  else
    pass "$name"
  fi
}

expect_pass "accepts a scoped subject" $'feat(skills): add reviewer support\n'
expect_reject "rejects an unscoped subject with an example" $'feat: add reviewer support\n'
if ! grep -q 'feat(skills): add reviewer support' "$test_root/output"; then
  fail "scope error includes a valid example"
else
  pass "scope error includes a valid example"
fi
expect_reject "rejects an empty scope" $'feat(): add reviewer support\n'
expect_reject "rejects an uppercase scope" $'feat(Skills): add reviewer support\n'
expect_reject "rejects malformed scope separators" $'feat(pre--commit): add reviewer support\n'
expect_pass "accepts a hyphenated scope" $'chore(pre-commit): update hooks\n'
expect_pass "accepts a breaking-change marker" $'feat(skills)!: change the skill contract\n'
expect_pass "ignores comments and blank lines before the subject" $'# Commit message\n\nfeat(skills): add reviewer support\n'
expect_reject "rejects a comment-only message" $'# Commit message\n\n'

{
  printf 'feat(skills): accepts a large body\n\n'
  head -c 1048576 /dev/zero | tr '\000' 'x'
  printf '\n'
} >"$test_root/message"
if "$checker" "$test_root/message" >"$test_root/output" 2>&1; then
  pass "accepts a scoped subject with a large body"
else
  fail "accepts a scoped subject with a large body"
  cat "$test_root/output" >&2
fi

expect_pass "exempts a fixup message" $'fixup! feat: update old commit\n'
expect_pass "exempts a squash message" $'squash! feat: update old commit\n'
expect_pass "exempts an amend message" $'amend! feat: update old commit\n'
expect_pass "exempts stacked temporary prefixes" $'fixup! squash! feat: update old commit\n'

if [ "$failures" -ne 0 ]; then
  printf '%s failure(s)\n' "$failures" >&2
  exit 1
fi
printf 'all commit-scope cases passed\n'
