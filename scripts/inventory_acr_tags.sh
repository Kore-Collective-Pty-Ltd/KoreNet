#!/usr/bin/env bash
set -euo pipefail

ACR_NAME="${ACR_NAME:-korenetsacr}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_LIST="${1:-$REPO_ROOT/build_list.csv}"
TAG="${TAG:-7.7.7}"
MISSING_OUT="${2:-$REPO_ROOT/missing_tags.csv}"
PRESENT_OUT="${3:-$REPO_ROOT/present_tags.csv}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI (az) is required" >&2
  exit 1
fi

if [ ! -f "$BUILD_LIST" ]; then
  echo "Build list not found: $BUILD_LIST" >&2
  exit 1
fi

echo "module,repo,tag" > "$MISSING_OUT"
echo "module,repo,tag" > "$PRESENT_OUT"

tail -n +2 "$BUILD_LIST" | while IFS=, read -r status module repo dockerfile context; do
  [ "$status" != "OK" ] && continue
  module="$(echo "$module" | xargs)"
  repo="$(echo "$repo" | xargs)"

  if az acr repository show-tags --name "$ACR_NAME" --repository "$repo" --query "[?@=='$TAG']|length(@)" -o tsv 2>/dev/null | grep -q '^1$'; then
    echo "$module,$repo,$TAG" >> "$PRESENT_OUT"
  else
    echo "$module,$repo,$TAG" >> "$MISSING_OUT"
  fi
done

echo "Inventoried ACR tags. Missing: $(($(wc -l < "$MISSING_OUT")-1)), Present: $(($(wc -l < "$PRESENT_OUT")-1))"
echo "Missing list: $MISSING_OUT"
echo "Present list: $PRESENT_OUT"
