#!/usr/bin/env bash
set -euo pipefail

# A git hook exports the repository's location (GIT_DIR, GIT_INDEX_FILE, ...).
# Tests that run git in a temp dir would otherwise write into this repository.
# shellcheck disable=SC2046
unset $(git rev-parse --local-env-vars)

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/.." && pwd -P)"

status=0
for t in "$script_dir"/tests/*_test.sh "$repo_root"/tools/*/tests/*_test.sh; do
  [ -e "$t" ] || continue
  echo "== $(basename "$t")"
  bash "$t" || status=1
done
for dir in "$script_dir/tests" "$repo_root"/tools/*/tests "$repo_root"/shared/skills/*/scripts/tests; do
  compgen -G "$dir/*_test.py" >/dev/null || continue
  echo "== ${dir#"$repo_root"/}"
  python3 -m unittest discover -s "$dir" -t "$dir" -p '*_test.py' || status=1
done
exit $status
