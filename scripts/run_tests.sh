#!/usr/bin/env bash
set -euo pipefail

# xargs starts no further file once one exits with 255.
failure_status=255
case "${1:-}" in
"") ;;
--all) failure_status=1 ;;
*)
  echo "usage: run_tests.sh [--all]" >&2
  exit 2
  ;;
esac

# A git hook exports the repository's location (GIT_DIR, GIT_INDEX_FILE, ...).
# Tests that run git in a temp dir would otherwise write into this repository.
# shellcheck disable=SC2046
unset $(git rev-parse --local-env-vars)

cd "$(dirname "${BASH_SOURCE[0]}")/.."

list_test_files() {
  # The slowest suites come first, so none of them is left running alone at the end.
  local file
  for file in tools/*/tests/*_test.py shared/skills/*/scripts/tests/*_test.py scripts/tests/*_test.{py,sh} \
    tools/*/tests/*_test.sh; do
    [ ! -e "$file" ] || printf '%s\0' "$PWD/$file"
  done
}

run_test_file() {
  case "$1" in
  *.sh) bash "$1" ;;
  *) python3 -m unittest discover -s "$(dirname "$1")" -t "$(dirname "$1")" -p "$(basename "$1")" ;;
  esac
}

report_test_file() {
  local output name="${1#"$PWD"/}"
  if output="$(run_test_file "$1" 2>&1)"; then
    echo "ok $name $(grep -o 'skipped=[0-9]*' <<<"$output" || :)"
    return
  fi
  printf 'FAILED %s\n%s\n' "$name" "$output"
  exit "$failure_status"
}

# Tests that sync every write to disk spend most of their time waiting, and parallel runs queue for it.
use_ram_disk() {
  local device volume="run-tests-$$"
  command -v hdiutil >/dev/null || return 0
  device="$(hdiutil attach -nomount ram://4194304 2>/dev/null | awk '{print $1}')" || return 0
  # shellcheck disable=SC2064
  trap "hdiutil detach -force '$device' >/dev/null 2>&1" EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  diskutil erasevolume APFS "$volume" "$device" >/dev/null || return 0
  export TMPDIR="/Volumes/$volume"
}

export failure_status
export -f run_test_file report_test_file

[ -n "$(list_test_files | tr '\0' '\n')" ] || {
  echo "run_tests.sh: found no test files" >&2
  exit 1
}
use_ram_disk
jobs="${TEST_JOBS:-$(getconf _NPROCESSORS_ONLN)}"
# shellcheck disable=SC2016
list_test_files | xargs -0 -n 1 -P "$jobs" bash -c 'report_test_file "$1"' run_tests || exit 1
