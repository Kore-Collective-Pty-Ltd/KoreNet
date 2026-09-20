#!/usr/bin/env bash
# Run KoreNet PostgreSQL migration orchestration (dependency-ordered apply + optional GFO-36 backfill).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"

DRY_RUN=0
TARGET=""
BACKFILL=0
SUMMARY_OUT=""

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --target) TARGET="${2:-}"; shift 2 ;;
    --backfill-gfo36) BACKFILL=1; shift ;;
    --summary-out) SUMMARY_OUT="${2:-}"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

ARGS=()
[ "${DRY_RUN}" -eq 1 ] && ARGS+=(--dry-run)
[ -n "${TARGET}" ] && ARGS+=(--target "${TARGET}")
[ "${BACKFILL}" -eq 1 ] && ARGS+=(--backfill-gfo36)
[ -n "${SUMMARY_OUT}" ] && ARGS+=(--summary-out "${SUMMARY_OUT}")

echo "Running persistence migration orchestration..."
python3 "${REPO_ROOT}/scripts/orchestrate_migrations.py" "${ARGS[@]}"
