#!/usr/bin/env bash
# Orchestrate all KoreNet Key Vault -> k8s secret sync scripts for go-live.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"

log() { echo "[$(date '+%H:%M:%S')] $*"; }

run_sync() {
  local script="$1"
  if [ -x "${script}" ]; then
    log "Running $(basename "${script}")..."
    "${script}"
  else
    log "SKIP missing executable: ${script}"
  fi
}

export KORENET_SECRET_NAMESPACES="${KORENET_SECRET_NAMESPACES:-default,korenet}"
export NAMESPACES="${NAMESPACES:-default korenet}"

run_sync "${REPO_ROOT}/scripts/sync_korenet_managed_service_secrets.sh"
run_sync "${REPO_ROOT}/Scripts/deploy/sync-redis-secrets-from-kv.sh"
run_sync "${REPO_ROOT}/Scripts/deploy/sync-citibank-secrets-from-kv.sh"

if [ -x "${REPO_ROOT}/Scripts/deploy/run-persistence-migration-orchestration.sh" ]; then
  if [ "${KORENET_SKIP_MIGRATION_ORCHESTRATION:-0}" != "1" ]; then
    log "Running persistence migration orchestration (set KORENET_SKIP_MIGRATION_ORCHESTRATION=1 to skip)"
    "${REPO_ROOT}/Scripts/deploy/run-persistence-migration-orchestration.sh" \
      --target persistence \
      --backfill-gfo36 \
      || log "WARN: migration orchestration skipped/failed (non-fatal during secret sync)"
  fi
fi

log "All KoreNet secret sync scripts completed"
