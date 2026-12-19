#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "usage: $(basename "$0") <agy|claude|codex|opencode> <plugin> <source>" >&2
  exit 2
}

[ "$#" -eq 3 ] || usage
harness="$1"
plugin="$2"
source_ref="$3"

case "$harness" in
agy | claude | codex | opencode) ;;
*)
  echo "install-plugin.sh: unsupported harness '$harness'" >&2
  exit 1
  ;;
esac

repo="${source_ref%@*}"
if ! [[ "$repo" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]]; then
  echo "install-plugin.sh: source '$source_ref' is not an owner/repo reference" >&2
  exit 1
fi

script_dir="$(cd "${BASH_SOURCE[0]%/*}" && pwd -P)"
config_root="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
cache_root="${PLUGIN_CACHE_DIR:-$script_dir/../.cache/plugins}"
plugin_config="${PLUGIN_ADAPTER_DIR:-$script_dir/../plugins}/$plugin"
adapter="$plugin_config/$harness.md"
subset="$plugin_config/skills.txt"
checkout="$cache_root/${repo##*/}"

stage() {
  local name="$1"
  shift
  if ! "$@"; then
    echo "install-plugin.sh: $harness $name step failed: $*" >&2
    exit 1
  fi
}

prepare_checkout() {
  local ref="HEAD"
  case "$source_ref" in *@*) ref="${source_ref##*@}" ;; esac
  if ! command -v git >/dev/null 2>&1; then
    echo "install-plugin.sh: git is not on PATH; run 'make install-dependencies' first" >&2
    exit 1
  fi
  if [ -d "$checkout/.git" ]; then
    stage fetch git -C "$checkout" fetch --quiet --tags origin
  else
    mkdir -p "$cache_root"
    stage clone git clone --quiet "https://github.com/$repo" "$checkout"
  fi
  stage checkout git -C "$checkout" checkout --quiet --force "$ref"
}

skills_dir_for_harness() {
  case "$harness" in
  claude) printf '%s' "$HOME/.claude/skills" ;;
  codex) printf '%s' "$HOME/.agents/skills" ;;
  agy) printf '%s' "$HOME/.gemini/config/skills" ;;
  opencode) printf '%s' "$config_root/skills" ;;
  esac
}

if [ -f "$subset" ]; then
  if adapters="$(compgen -G "$plugin_config/*.md")"; then
    echo "install-plugin.sh: $plugin has both skills.txt and an adapter: ${adapters//$'\n'/ }" >&2
    exit 1
  fi
  prepare_checkout
  # pstack's text is what names these skills, so the subset must cover every name it uses.
  stage check python3 "$script_dir/install_skill_subset.py" check "$checkout/harness/pstack/claude-code" "$checkout/$plugin" "$subset"
  stage install python3 "$script_dir/install_skill_subset.py" install "$checkout/$plugin" "$subset" "$(skills_dir_for_harness)"
  exit 0
fi

# A Cursor plugin with our adapter for this harness installs from a tree assembled out of its Claude Code build.
if [ "$harness" != claude ] && [ -f "$adapter" ]; then
  prepare_checkout
  tree="$checkout/harness/$plugin/claude-code"
  if [ ! -d "$tree" ]; then
    echo "install-plugin.sh: $harness assemble step failed: harness/$plugin/claude-code is absent from the checkout" >&2
    exit 1
  fi
  install_path="$(stage assemble python3 "$script_dir/assemble_adapted_plugin.py" assemble "$harness" "$tree" "$adapter" "$cache_root/adapted/$harness")"
  case "$harness" in
  opencode)
    stage install python3 "$script_dir/assemble_adapted_plugin.py" install-opencode "$install_path" "$config_root"
    exit 0
    ;;
  esac
  ADAPTED_INSTALL_PATH="$install_path"
fi

if [ -z "${ADAPTED_INSTALL_PATH:-}" ] && [ "$harness" = agy ] && [[ "$source_ref" == *@* ]]; then
  echo "install-plugin.sh: agy does not support pinned refs in '$source_ref'" >&2
  exit 1
fi

if [ "$harness" = opencode ]; then
  prepare_checkout

  replace_file_atomically() {
    local src="$1" dest="$2"
    if [ ! -f "$src" ]; then
      echo "install-plugin.sh: opencode copy step failed: $src is absent from the checkout" >&2
      exit 1
    fi
    mkdir -p "$(dirname "$dest")"
    stage copy cp "$src" "$dest.tmp"
    stage copy mv "$dest.tmp" "$dest"
    stage copy cmp -s "$src" "$dest"
  }

  replace_file_atomically "$checkout/skills/$plugin/SKILL.md" "$config_root/skills/$plugin/SKILL.md"
  replace_file_atomically "$checkout/.opencode/command/$plugin.md" "$config_root/commands/$plugin.md"
  exit 0
fi

if ! command -v "$harness" >/dev/null 2>&1; then
  echo "install-plugin.sh: $harness is not on PATH; run 'make install-dependencies' first" >&2
  exit 1
fi

marketplace="${repo##*/}"
if [ -n "${ADAPTED_INSTALL_PATH:-}" ]; then
  marketplace=agents-dotfiles-adapted
fi
selector="$plugin@$marketplace"

# A marketplace's name comes from its own manifest, not its repo (cursor/plugins is cursor-plugins).
find_claude_marketplace_name() {
  claude plugin marketplace list 2>/dev/null | awk -v source="Source: GitHub ($repo)" '
    index($0, source) { print name; exit }
    NF && $1 != "Source:" { name = $NF }'
}

marketplace_present() {
  case "$harness" in
  claude) claude plugin marketplace list 2>/dev/null | grep -qF "($repo)" ;;
  codex) codex plugin marketplace list 2>/dev/null |
    awk -v m="$marketplace" 'NR > 1 && $1 == m { found = 1 } END { exit !found }' ;;
  esac
}

plugin_present() {
  case "$harness" in
  claude) claude plugin list 2>/dev/null |
    awk -v s="$selector" '$2 == s { found = 1 } END { exit !found }' ;;
  codex) codex plugin list 2>/dev/null |
    awk -v s="$selector" '$1 == s && $0 !~ /not installed/ { found = 1 } END { exit !found }' ;;
  agy) agy plugin list --json 2>/dev/null | awk -v p="$plugin" '
    {
      while (match($0, /"name"[[:space:]]*:[[:space:]]*"/)) {
        $0 = substr($0, RSTART + RLENGTH)
        if (substr($0, 1, index($0, "\"") - 1) == p) found = 1
      }
    }
    END { exit !found }' ;;
  esac
}

ensure() {
  local state="$1"
  shift
  if "$@"; then
    return 0
  fi
  if "${state}_present"; then
    echo "install-plugin.sh: $harness $state already present, continuing" >&2
    return 0
  fi
  echo "install-plugin.sh: $harness $state step failed: $*" >&2
  return 1
}

case "$harness" in
agy)
  if [ -n "${ADAPTED_INSTALL_PATH:-}" ]; then
    stage plugin agy plugin install "$ADAPTED_INSTALL_PATH"
  elif ! agy plugin install "https://github.com/$repo"; then
    echo "install-plugin.sh: agy plugin step failed: agy plugin install https://github.com/$repo" >&2
    exit 1
  fi
  if ! plugin_present; then
    echo "install-plugin.sh: agy plugin '$plugin' not found after installing $repo" >&2
    exit 1
  fi
  ;;
claude)
  ensure marketplace claude plugin marketplace add "$source_ref" --scope user
  listed_marketplace="$(find_claude_marketplace_name)"
  if [ -n "$listed_marketplace" ]; then
    selector="$plugin@$listed_marketplace"
  fi
  ensure plugin claude plugin install "$selector" --scope user --yes
  ;;
codex)
  if [ -n "${ADAPTED_INSTALL_PATH:-}" ]; then
    source_ref="$ADAPTED_INSTALL_PATH"
  fi
  ensure marketplace codex plugin marketplace add "$source_ref"
  ensure plugin codex plugin add "$selector"
  ;;
esac
