#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ] || [ ! -r "$1" ]; then
  printf 'Usage: %s <commit-message-file>\n' "${0##*/}" >&2
  exit 2
fi

subject="$(git stripspace --strip-comments <"$1" | sed -n '1p')"

if [[ "$subject" =~ ^(fixup|squash|amend)!([[:space:]]|$) ]]; then
  exit 0
fi

scope_pattern='^[[:alnum:]-]+\(([a-z0-9]+(-[a-z0-9]+)*)\)!?:'
if [[ "$subject" =~ $scope_pattern ]]; then
  exit 0
fi

printf 'Commit subject must include a lowercase scope: type(scope): subject\n' >&2
printf 'Example: feat(skills): add reviewer support\n' >&2
exit 1
