#!/usr/bin/env bash
set -euo pipefail

mode="${1:-install}"
case "$mode" in
install | --uninstall) ;;
*)
  echo "usage: setup-beads.sh [--uninstall]" >&2
  exit 2
  ;;
esac

beads_formula="beads"

fail() {
  echo "setup-beads: $1" >&2
  exit 1
}

has_command() {
  command -v "$1" >/dev/null 2>&1
}

is_homebrew_managed() {
  has_command brew && brew list --versions "$beads_formula" >/dev/null 2>&1
}

install_bd() {
  has_command brew || fail "bd is not installed and homebrew is not available"
  brew install "$beads_formula" || fail "failed to install $beads_formula"
}

upgrade_bd() {
  brew upgrade "$beads_formula" || fail "failed to upgrade $beads_formula"
  bd info --whats-new || true
}

leave_bd_alone() {
  echo "setup-beads: leaving $(command -v bd) ($(bd version)) alone"
}

ensure_current_bd() {
  if ! has_command bd; then
    install_bd
    return
  fi
  if ! is_homebrew_managed; then
    leave_bd_alone
    return
  fi
  upgrade_bd
}

native_memory="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/native_memory.py"
native_memory_state="${XDG_STATE_HOME:-$HOME/.local/state}/agents-dotfiles/beads-native-memory.json"

restore_native_memory() {
  python3 "$native_memory" restore --home "$HOME" --state "$native_memory_state" ||
    echo "setup-beads: native memory restore incomplete; continuing" >&2
}

restore_native_memory
[ "$mode" = install ] || exit 0
ensure_current_bd
