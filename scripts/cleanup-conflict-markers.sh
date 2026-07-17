#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-report}" # report|strip
MATCH='^(<<<<<<< |=======|>>>>>>> )'

FILES="$(git grep -lE "$MATCH" -- ':!**/*.lock' ':!**/*.tgz' ':!**/bin/**' ':!**/obj/**' ':!vendor' || true)"

if [[ -z "${FILES}" ]]; then
  echo "No conflict markers found."
  exit 0
fi

echo "Files with potential conflict markers:"
printf "%s\n" "${FILES}" | sort -u

if [[ "$MODE" == "strip" ]]; then
  echo "Stripping conflict marker lines from files"
  while read -r f; do
    [[ -n "$f" ]] || continue
    sed -i '/^<<<<<<< /d;/^=======/d;/^>>>>>>> /d' "$f"
  done <<< "$(printf "%s\n" "${FILES}")"
  echo "Done. Please review merges manually before committing."
fi
