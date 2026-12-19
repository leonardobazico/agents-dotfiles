#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
manifest="${PLUGIN_MANIFEST:-$script_dir/../plugins/manifest.tsv}"
installer="${PLUGIN_INSTALLER:-$script_dir/install-plugin.sh}"

if [ ! -f "$manifest" ]; then
  echo "install-plugins.sh: no manifest at $manifest" >&2
  exit 1
fi

read_auto_rows() {
  local line line_number=0 plugin harness source_ref install extra
  while IFS= read -r line || [ -n "$line" ]; do
    line_number=$((line_number + 1))
    case "$line" in '' | '#'*) continue ;; esac

    IFS=$'\t' read -r plugin harness source_ref install extra <<<"$line"
    if [ -n "${extra:-}" ] || [ -z "${install:-}" ]; then
      echo "$manifest:$line_number: expected 4 tab-separated columns" >&2
      exit 1
    fi

    case "$install" in
    auto) ;;
    manual | skip) continue ;;
    *)
      echo "$manifest:$line_number: unknown install value '$install'" >&2
      exit 1
      ;;
    esac

    printf '%s\t%s\t%s\t%s\n' "$line_number" "$plugin" "$harness" "$source_ref"
  done <"$manifest"
}

# Plugins from one repo share its checkout and may name each other, so their
# pinned refs must agree.
check_pinned_refs_agree() {
  awk -F'\t' -v manifest="$manifest" '
    {
      repo = $4; ref = $4
      if (!sub(/@.*/, "", repo) || repo !~ /^[A-Za-z0-9._-]+\/[A-Za-z0-9._-]+$/) next
      sub(/^[^@]*@/, "", ref)
      for (i = 1; i <= count; i++) {
        if (repos[i] != repo || plugins[i] == $2 || refs[i] == ref) continue
        printf "%s:%s: %s pinned to %s, but line %s pins %s\n",
          manifest, $1, repo, ref, lines[i], refs[i] > "/dev/stderr"
        failed = 1
      }
      count++; repos[count] = repo; plugins[count] = $2; refs[count] = ref; lines[count] = $1
    }
    END { exit failed }'
}

auto_rows="$(read_auto_rows)"
[ -n "$auto_rows" ] || exit 0
check_pinned_refs_agree <<<"$auto_rows"

status=0
while IFS=$'\t' read -r _ plugin harness source_ref; do
  # The loop holds the rows on stdin; an installer that read stdin would
  # consume the remaining rows.
  "$installer" "$harness" "$plugin" "$source_ref" </dev/null || status=1
done <<<"$auto_rows"

exit "$status"
