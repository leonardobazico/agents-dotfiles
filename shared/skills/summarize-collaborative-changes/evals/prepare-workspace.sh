#!/bin/bash
set -euo pipefail

evals_dir="$(cd "$(dirname "$0")" && pwd)"
source_repo="$(git -C "$evals_dir" rev-parse --show-toplevel)"
revision="$(cat "$evals_dir/history-revision")"
skill_dir=shared/skills/summarize-collaborative-changes

git clone --quiet --no-tags "$source_repo" .
git remote remove origin
git reset --quiet --hard "$revision"
rm -rf "$skill_dir/SKILL.md" "$skill_dir/evals"
git -c user.name=eval -c user.email=eval@example.invalid commit --quiet --no-verify --allow-empty -am "chore: prepare eval workspace"
