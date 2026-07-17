#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODULES_JSON="$REPO_ROOT/modules.json"
MANIFESTS_DIR="$REPO_ROOT/manifests/modules"
OUT_FILE="${1:-$REPO_ROOT/build_list.csv}"

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required" >&2
  exit 1
fi

tmpfile="$(mktemp)"
: > "$tmpfile"

jq -r '.korenet_modules[] | [.name, .container_name, .dockerfile] | @tsv' "$MODULES_JSON" | while IFS=$'\t' read -r name container dockerfile; do
  [ -z "$name" ] && continue
  [ -z "$container" ] && continue
  [ -z "$dockerfile" ] && continue

  repo="korenet/${container}"
  image_re="korenetsacr\.azurecr\.io/${repo}:4\.5\.2"

  if grep -RqsE "$image_re" "$MANIFESTS_DIR"; then
    if [[ "$dockerfile" == Dockerfile.* ]]; then
      context="."
      df_path="$REPO_ROOT/$dockerfile"
    else
      context_dir="$(dirname "$dockerfile")"
      context="$REPO_ROOT/$context_dir"
      df_path="$REPO_ROOT/$dockerfile"
    fi

    if [ ! -f "$df_path" ]; then
      echo "WARN,missing_dockerfile,$name,$repo,$df_path" >> "$tmpfile"
      continue
    fi

    echo "OK,$name,$repo,$df_path,$context" >> "$tmpfile"
  fi
done

echo "status,module,repo,dockerfile,context" > "$OUT_FILE"
sort "$tmpfile" >> "$OUT_FILE"
rm -f "$tmpfile"

echo "Wrote $OUT_FILE"
