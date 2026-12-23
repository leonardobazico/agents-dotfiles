#!/usr/bin/env bash
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
failures=0

fail() {
  echo "FAIL: $1"
  failures=$((failures + 1))
}
pass() { echo "ok: $1"; }

# Adopt-before-stow and restore-after-unstow are stow-package.sh's contract,
# covered by scripts/tests/stow_package_test.sh. What the Makefile owes is the
# wiring: each recipe hands that script the right action, package, and target.
for action in link relink; do
  plan="$(make -C "$repo_root" -n "$action-harnesses" HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
  if printf '%s' "$plan" | grep -q "stow-package.sh $action .*harnesses/claude /tmp/probe"; then
    pass "$action-harnesses delegates to stow-package.sh with the claude package"
  else
    fail "$action-harnesses delegates to stow-package.sh with the claude package"
  fi
done

plan="$(make -C "$repo_root" -n unlink-harnesses HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
if printf '%s' "$plan" | grep -q 'stow-package.sh unlink .*harnesses/claude /tmp/probe'; then
  pass "unlink-harnesses delegates to stow-package.sh with the claude package"
else
  fail "unlink-harnesses delegates to stow-package.sh with the claude package"
fi

# A dry run of the meta targets must expand the recipes it delegates to, so the
# commands can be inspected before any of them run.
plan="$(make -C "$repo_root" -n link-all HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
if printf '%s' "$plan" | grep -q 'stow-package.sh link .*harnesses/claude'; then
  pass "make -n link-all expands the harness commands"
else
  fail "make -n link-all expands the harness commands"
fi

# rtk setup runs through the script that guards settings.json.bak, never by
# calling `rtk init` from the recipe directly.

test_root="$(mktemp -d)"
trap 'rm -rf "$test_root"' EXIT
mkdir -p "$test_root/bin" "$test_root/claude" "$test_root/agents" "$test_root/skills"
for command_name in rtk brew; do
  cat >"$test_root/bin/$command_name" <<'SH'
#!/bin/sh
printf '%s\n' unexpected > "$PROBE_UNEXPECTED"
exit 99
SH
  chmod +x "$test_root/bin/$command_name"
done
if PATH="$test_root/bin:$PATH" PROBE_UNEXPECTED="$test_root/unexpected" \
  make -C "$repo_root" link-all HARNESSES=claude TARGET_claude="$test_root/claude" \
  AGENTS_MD_TARGETS="$test_root/agents" SKILLS_TARGETS="$test_root/skills" >/dev/null 2>&1 &&
  [ -L "$test_root/claude/settings.json" ] &&
  grep -q 'rtk hook claude' "$test_root/claude/settings.json" &&
  [ ! -e "$test_root/unexpected" ]; then
  pass "link-all links the committed hook without installing rtk or running init"
else
  fail "link-all links the committed hook without installing rtk or running init"
fi

for action in link relink unlink; do
  plan="$(make -C "$repo_root" -n "$action-harnesses" HARNESSES=codex TARGET_codex=/tmp/probe 2>&1)"
  if printf '%s' "$plan" | grep -q "stow-package.sh $action .*harnesses/codex /tmp/probe"; then
    pass "$action-harnesses delegates the codex package to TARGET_codex"
  else
    fail "$action-harnesses delegates the codex package to TARGET_codex"
  fi
done

plan="$(make -C "$repo_root" -n setup-rtk 2>&1)"
if printf '%s' "$plan" | grep -q 'link-tools'; then
  fail "setup-rtk does not link tool packages"
else
  pass "setup-rtk does not link tool packages"
fi

for probe in "TOOLS=beads TOOL_TARGETS_beads=" "TOOLS=bogus"; do
  # shellcheck disable=SC2086
  if plan="$(make -C "$repo_root" -n link-tools $probe 2>&1)"; then
    fail "link-tools fails loudly for $probe (exited 0: $plan)"
  elif printf '%s' "$plan" | grep -q 'TOOL_TARGETS'; then
    pass "link-tools fails loudly for $probe and names the missing variable"
  else
    fail "link-tools failure for $probe names TOOL_TARGETS (got: $plan)"
  fi
done

plan="$(make -C "$repo_root" -n link-all HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
if printf '%s' "$plan" | grep -q 'tools/'; then
  fail "link-all leaves tool packages alone"
else
  pass "link-all leaves tool packages alone"
fi

for target in setup-rtk teardown-rtk; do
  plan="$(make -C "$repo_root" -n "$target" 2>&1)"
  if printf '%s' "$plan" | grep -q 'tools/rtk/setup-rtk.sh'; then
    pass "$target runs through the relocated setup script"
  else
    fail "$target runs through the relocated setup script"
  fi
done

for target in install-dependencies install-plugins; do
  plan="$(make -C "$repo_root" -n "$target" 2>&1)"
  if printf '%s' "$plan" | grep -q "scripts/$target.sh"; then
    pass "$target runs through its script"
  else
    fail "$target runs through its script (got: $plan)"
  fi
done

plan="$(make -C "$repo_root" -n link-all HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
if printf '%s' "$plan" | grep -qE 'install-(dependencies|plugins)\.sh'; then
  fail "link-all installs nothing"
else
  pass "link-all installs nothing"
fi

plan="$(make -C "$repo_root" -n setup-dev 2>&1)"
if printf '%s' "$plan" | grep -q 'scripts/install-dependencies.sh' &&
  printf '%s' "$plan" | grep -q 'pre-commit install --install-hooks'; then
  pass "setup-dev installs dependencies and the pre-commit hooks"
else
  fail "setup-dev installs dependencies and the pre-commit hooks (got: $plan)"
fi

agy_home="$test_root/antigravity-home"
mkdir -p "$agy_home"

plan="$(HOME="$agy_home" make -C "$repo_root" -n link-agents-md 2>&1)"
if printf '%s' "$plan" | grep -q -- "--target=$agy_home/.gemini/config "; then
  pass "link-agents-md targets ~/.gemini/config by default"
else
  fail "link-agents-md targets ~/.gemini/config by default (got: $plan)"
fi

plan="$(HOME="$agy_home" make -C "$repo_root" -n link-skills 2>&1)"
if printf '%s' "$plan" | grep -q -- "--target=$agy_home/.gemini/config/skills "; then
  pass "link-skills targets ~/.gemini/config/skills by default"
else
  fail "link-skills targets ~/.gemini/config/skills by default (got: $plan)"
fi

if HOME="$agy_home" make -C "$repo_root" link-agents-md link-skills >/dev/null 2>&1 &&
  [ -d "$agy_home/.gemini/config" ] &&
  [ ! -L "$agy_home/.gemini/config" ] &&
  [ -L "$agy_home/.gemini/config/AGENTS.md" ] &&
  [ -L "$agy_home/.gemini/config/skills/count-tokens" ] &&
  HOME="$agy_home" make -C "$repo_root" unlink-agents-md unlink-skills >/dev/null 2>&1 &&
  [ ! -e "$agy_home/.gemini/config/AGENTS.md" ] &&
  [ ! -e "$agy_home/.gemini/config/skills/count-tokens" ]; then
  pass "default link/unlink stows and removes Antigravity AGENTS.md and skills without folding"
else
  fail "default link/unlink stows and removes Antigravity AGENTS.md and skills without folding"
fi

plan="$(make -C "$repo_root" -n setup-git-for-agy 2>&1)"
if printf '%s' "$plan" | grep -q 'scripts/setup_git_for_agy.py'; then
  pass "setup-git-for-agy runs through its script"
else
  fail "setup-git-for-agy runs through its script (got: $plan)"
fi

plan="$(make -C "$repo_root" -n link-all HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
if printf '%s' "$plan" | grep -q 'setup_git_for_agy\.py'; then
  fail "link-all leaves setup-git-for-agy alone"
else
  pass "link-all leaves setup-git-for-agy alone"
fi

plan="$(make -C "$repo_root" -n link-tools TOOLS=beads TARGET_beads_antigravity=/tmp/a TARGET_beads_bin=/tmp/b 2>&1)"
if printf '%s' "$plan" | grep -q 'tools/beads/antigravity /tmp/a' &&
  printf '%s' "$plan" | grep -q 'tools/beads/bin /tmp/b'; then
  pass "link-tools stows the beads antigravity and bin packages"
else
  fail "link-tools stows the beads antigravity and bin packages (got: $plan)"
fi

plan="$(make -C "$repo_root" -n link-tools TARGET_usage_bin=/tmp/u 2>&1)"
if printf '%s' "$plan" | grep -q 'tools/usage/bin /tmp/u'; then
  pass "link-tools stows the usage bin package"
else
  fail "link-tools stows the usage bin package (got: $plan)"
fi

plan="$(make -C "$repo_root" -n link-all HARNESSES=claude TARGET_claude=/tmp/probe 2>&1)"
if printf '%s' "$plan" | grep -q 'tools/'; then
  fail "link-all leaves tool packages alone"
else
  pass "link-all leaves tool packages alone"
fi

plan="$(make -C "$repo_root" -n usage-current 2>&1)"
if printf '%s' "$plan" | grep -q 'tools/usage/bin/usage-log current'; then
  pass "usage-current shows the usage log through today"
else
  fail "usage-current shows the usage log through today (got: $plan)"
fi

plan="$(make -C "$repo_root" -n beads-push 2>&1)"
if printf '%s' "$plan" | grep -q 'tools/beads/beads-push.sh'; then
  pass "beads-push calls the guarded script"
else
  fail "beads-push calls the guarded script (got: $plan)"
fi

beads_bin="$test_root/beads-stubs"
beads_agy="$test_root/beads-agy"
beads_local_bin="$test_root/beads-local-bin"
mkdir -p "$beads_bin"
for command_name in brew bd; do
  printf '#!/bin/sh\nexit 0\n' >"$beads_bin/$command_name"
  chmod +x "$beads_bin/$command_name"
done
beads_make() {
  HOME="$test_root/beads-home" XDG_STATE_HOME="$test_root/beads-state" PATH="$beads_bin:$PATH" \
    make -C "$repo_root" "$1" \
    TARGET_beads_antigravity="$beads_agy" TARGET_beads_bin="$beads_local_bin" >/dev/null 2>&1
}
beads_links_present() {
  [ -L "$beads_agy/hooks.json" ] && [ -L "$beads_local_bin/bd-guard" ] &&
    [ -L "$beads_local_bin/beads-antigravity-prime" ]
}
if beads_make setup-beads && beads_links_present &&
  beads_make setup-beads && beads_links_present &&
  [ -z "$(find "$beads_agy" "$beads_local_bin" -name '*.bak')" ]; then
  pass "setup-beads links the beads packages and a rerun adds no backups"
else
  fail "setup-beads links the beads packages and a rerun adds no backups"
fi

if beads_make teardown-beads &&
  [ ! -e "$beads_agy/hooks.json" ] && [ ! -e "$beads_local_bin/bd-guard" ] &&
  [ ! -e "$beads_local_bin/beads-antigravity-prime" ]; then
  pass "teardown-beads removes the beads links"
else
  fail "teardown-beads removes the beads links"
fi

if [ "$failures" -ne 0 ]; then
  echo "$failures failure(s)"
  exit 1
fi
echo "all makefile target cases passed"
