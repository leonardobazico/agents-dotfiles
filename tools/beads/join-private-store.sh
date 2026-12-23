#!/usr/bin/env bash
set -euo pipefail

remote_name="private"

refuse() {
  echo "beads-join: refused: $1" >&2
  exit 1
}

[ ! -e .beads ] || refuse "this repo already has a beads store (.beads/)"

remote_url="${BEADS_PRIVATE_REMOTE:-}"
if [ -z "$remote_url" ]; then
  printf 'Private beads remote (git URL): ' >&2
  read -r remote_url || true
fi

[ -n "$remote_url" ] || refuse "no remote given"
case "$remote_url" in
-*) refuse "a remote cannot start with -" ;;
esac

bd init --stealth --skip-hooks --skip-agents
bd dolt remote add "$remote_name" "$remote_url"
bd dolt pull --remote "$remote_name"
"$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/bin/beads-init" --adopt
