#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
script="$repo_root/tools/beads/beads-push.sh"
test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
failures=0

pass() { echo "ok: $1"; }
fail() {
  echo "FAIL: $1" >&2
  failures=$((failures + 1))
}

if ! command -v gitleaks >/dev/null 2>&1; then
  echo "skip: gitleaks not installed"
  exit 0
fi
gitleaks_dir="$(dirname "$(command -v gitleaks)")"

make_bd_stub() {
  cat >"$bin/bd" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$BD_LOG"
if [ "$1" = export ]; then
  [ "${BD_EXPORT_FAILS:-0}" = 1 ] && exit 1
  [ "${BD_EXPORT_NOFILE:-0}" = 1 ] && exit 0
  while [ $# -gt 0 ]; do
    [ "$1" = -o ] && out="$2"
    shift
  done
  printf '%s\n' "$BD_EXPORT_BODY" > "$out"
fi
exit 0
SH
  chmod +x "$bin/bd"
}

make_failing_gitleaks_stub() {
  printf '#!/bin/sh\nexit 1\n' >"$bin/gitleaks"
  chmod +x "$bin/gitleaks"
}

assert_temp_export_removed() {
  if [ -z "$(find "$case_dir" -mindepth 1 -maxdepth 1 -not -name bin -not -name out -not -name bd.log)" ]; then
    pass "$1: temp export is removed"
    return
  fi
  fail "$1: temp export is removed"
}

run_push() {
  local case_name="$1"
  case_dir="$test_root/$case_name"
  bin="$case_dir/bin"
  mkdir -p "$bin"
  : >"$case_dir/bd.log"
  make_bd_stub
  shift
  [[ " $* " == *" BD_GITLEAKS_FAILS=1 "* ]] && make_failing_gitleaks_stub
  env BD_LOG="$case_dir/bd.log" PATH="$bin:$gitleaks_dir:/usr/bin:/bin" TMPDIR="$case_dir" "$@" \
    bash "$script" >"$case_dir/out" 2>&1
  status=$?
  assert_temp_export_removed "$case_name"
}

push_count() { grep -c '^dolt push' "$case_dir/bd.log"; }

expect_refused() {
  local name="$1" reason="$2"
  if [ "$status" -eq 1 ] && [ "$(push_count)" -eq 0 ] && grep -q "^beads-push: refused: .*$reason" "$case_dir/out"; then
    pass "$name"
    return
  fi
  fail "$name (status $status, out: $(cat "$case_dir/out"))"
}

secret="$(printf 'AKIA%s' 'ZXQ7MWPL3N5RJ4KD')"

run_push secret "BD_EXPORT_BODY={\"notes\":\"aws_access_key_id=$secret\"}"
expect_refused "export containing a secret is refused" "secret"
if grep -qF "$secret" "$case_dir/out"; then
  fail "refusal output never prints the secret"
else
  pass "refusal output never prints the secret"
fi

run_push homepath 'BD_EXPORT_BODY={"notes":"see /Users/me/x"}'
expect_refused "export containing a home path is refused" "home path"

run_push exportfail 'BD_EXPORT_BODY=x' BD_EXPORT_FAILS=1
expect_refused "failed export is refused" "bd export failed"

run_push nofile 'BD_EXPORT_BODY=x' BD_EXPORT_NOFILE=1
expect_refused "export writing no file is refused" "wrote no file"

run_push gitleakserror 'BD_EXPORT_BODY={"title":"fine"}' BD_GITLEAKS_FAILS=1
expect_refused "gitleaks failure is refused" "gitleaks"

run_push clean 'BD_EXPORT_BODY={"title":"fine"}'
if [ "$status" -eq 0 ] && [ "$(push_count)" -eq 1 ] &&
  grep -qx 'dolt push --remote private --no-adopt' "$case_dir/bd.log" &&
  grep -q '^export --all -o ' "$case_dir/bd.log"; then
  pass "clean export pushes once to private"
else
  fail "clean export pushes once to private (status $status, log: $(cat "$case_dir/bd.log"))"
fi

if [ "$failures" -ne 0 ]; then
  echo "$failures failure(s)"
  exit 1
fi
echo "all beads-push cases passed"
