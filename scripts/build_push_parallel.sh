#!/usr/bin/env bash
set -euo pipefail

ACR_FQDN="${ACR_FQDN:-korenetsacr.azurecr.io}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_LIST="${1:-$REPO_ROOT/build_list.csv}"
TAG="${TAG:-7.7.7}"
PARALLEL="${PARALLEL:-6}"
LOG_DIR="${LOG_DIR:-$REPO_ROOT/logs}"
mkdir -p "$LOG_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker is required" >&2
  exit 1
fi

if [ ! -f "$BUILD_LIST" ]; then
  echo "Build list not found: $BUILD_LIST" >&2
  exit 1
fi

build_one() {
  local module="$1"
  local repo="$2"
  local dockerfile="$3"
  local context="$4"

  local image="${ACR_FQDN}/${repo}:${TAG}"
  local log_base="$LOG_DIR/${module// /_}"
  local build_log="${log_base}.build.log"
  local push_log="${log_base}.push.log"

  echo "[START] $module -> $image"
  if ! docker build -t "$image" -f "$dockerfile" "$context" >"$build_log" 2>&1; then
    echo "[FAIL][BUILD] $module (see $build_log)"
    return 1
  fi

  if ! docker push "$image" >"$push_log" 2>&1; then
    echo "[FAIL][PUSH]  $module (see $push_log)"
    return 2
  fi
  echo "[OK] $module -> $image"
}

export -f build_one
export ACR_FQDN TAG LOG_DIR

WORKLIST="$(mktemp)"
tail -n +2 "$BUILD_LIST" | while IFS=, read -r status module repo dockerfile context; do
  [ "$status" != "OK" ] && continue
  echo "$module|$repo|$dockerfile|$context"
done > "$WORKLIST"

cat "$WORKLIST" | xargs -P "$PARALLEL" -I{} bash -c 'IFS="|" read -r m r d c <<< "{}"; build_one "$m" "$r" "$d" "$c"'
rm -f "$WORKLIST"

echo "Parallel build/push complete. Logs in $LOG_DIR"
