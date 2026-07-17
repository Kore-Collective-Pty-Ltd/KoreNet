#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODULES_JSON="$REPO_ROOT/modules.json"
NEW_TAG="${1:-7.7.7}"
OUT="${2:-$REPO_ROOT/modules.json}"

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required" >&2
  exit 1
fi

jq --arg tag "$NEW_TAG" '
  .korenet_modules = (.korenet_modules | map(.current_version = $tag))
' "$MODULES_JSON" > "$OUT.tmp" && mv "$OUT.tmp" "$OUT"

echo "Updated current_version to $NEW_TAG in $OUT"
