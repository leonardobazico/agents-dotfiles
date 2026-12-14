#!/usr/bin/env bash
set -euo pipefail

remote_name="private"
home_path_pattern='/(Users|home)/[^/[:space:]]+'

refuse() {
  echo "beads-push: refused: $1" >&2
  exit 1
}

export_dir="$(mktemp -d)"
trap 'rm -rf "$export_dir"' EXIT
export_file="$export_dir/beads-export.jsonl"

bd export --all -o "$export_file" || refuse "bd export failed"

gitleaks dir --redact --no-banner "$export_dir" >/dev/null 2>&1 ||
  refuse "gitleaks found a secret or failed to scan the export"

[ -f "$export_file" ] || refuse "bd export wrote no file"

home_path_scan_status=0
grep -qE "$home_path_pattern" "$export_file" || home_path_scan_status=$?
[ "$home_path_scan_status" -eq 1 ] || refuse "export contains a home path or the home-path scan failed"

bd dolt push --remote "$remote_name" --no-adopt
