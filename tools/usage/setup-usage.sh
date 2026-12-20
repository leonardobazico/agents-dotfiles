#!/usr/bin/env bash
set -euo pipefail

plugin="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/antigravity-plugin"

if ! command -v agy >/dev/null 2>&1; then
  echo "setup-usage: agy not found on PATH; skipping the Antigravity plugin"
  exit 0
fi

agy plugin install "$plugin"
