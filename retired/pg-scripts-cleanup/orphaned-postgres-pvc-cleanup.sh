#!/usr/bin/env bash
# =============================================================================
# orphaned-postgres-pvc-cleanup.sh
# -----------------------------------------------------------------------------
# Reclaims the ORPHANED in-cluster Postgres PVCs left behind when the old
# in-cluster Postgres StatefulSets were deleted. KoreNet's database is a MANAGED
# Azure PostgreSQL Flexible Server — there is no in-cluster Postgres server, and
# these PVCs are bound to nothing (Used By: <none>). They only cost storage.
#
# Verified orphaned (StatefulSets: none; Used By: <none>) on 2026-07-09:
#   default/data-korenet-postgresql-0            100Gi
#   default/data-release-name-postgresql-0       100Gi
#   default/data-korenet-umbrella-postgresql-0    20Gi
#   default/postgres-storage-postgres-0           10Gi
#   default/data-korenet-priority-postgresql-0     8Gi
#   default/data-postgresql-0                       8Gi
#   default/data-swift-orchestrator-postgresql-0    8Gi
#   korenet/data-korenet-core-postgresql-0        100Gi
#
# SAFETY MODEL (fail-safe, operator-run)
#   - DRY-RUN by default. Nothing is snapshotted or deleted unless you pass --apply.
#   - Before deleting ANY PVC it RE-VERIFIES at runtime that the PVC's `Used By`
#     is empty; if anything is using it, that PVC is SKIPPED (never force-deleted).
#   - Before each delete it creates an Azure disk SNAPSHOT of the underlying PV as
#     a rollback point (unless --no-snapshot). Delete only proceeds if the
#     snapshot succeeded.
#   - This is DESTRUCTIVE storage reclamation. Run it in a maintenance window.
#     It is NOT wired to run automatically anywhere.
#
# REQUIREMENTS: kubectl (cluster-admin), az (logged in to the subscription that
# owns the AKS node/disk resource group).
#
# USAGE
#   ./orphaned-postgres-pvc-cleanup.sh                 # dry-run: shows the plan
#   ./orphaned-postgres-pvc-cleanup.sh --apply         # snapshot + delete
#   ./orphaned-postgres-pvc-cleanup.sh --apply --no-snapshot   # delete WITHOUT snapshot (NOT advised)
#
# ENV
#   SNAPSHOT_RG   (optional) resource group to place disk snapshots in.
#                 Default: the disk's own resource group.
# =============================================================================
set -euo pipefail

APPLY=false
SNAPSHOT=true
INSTRUCTION_ID=""
for arg in "$@"; do
  case "$arg" in
    --apply)               APPLY=true ;;
    --no-snapshot)         SNAPSHOT=false ;;
    --instruction-id=*)    INSTRUCTION_ID="${arg#*=}" ;;
    -h|--help)             grep '^#' "$0" | sed 's/^# \{0,1\}//' | head -n 46; exit 0 ;;
    *) echo "Unknown arg: $arg" >&2; exit 2 ;;
  esac
done

# ns|pvc  — the 8 verified-orphaned Postgres PVCs
PVCS=(
  "default|data-korenet-postgresql-0"
  "default|data-release-name-postgresql-0"
  "default|data-korenet-umbrella-postgresql-0"
  "default|postgres-storage-postgres-0"
  "default|data-korenet-priority-postgresql-0"
  "default|data-postgresql-0"
  "default|data-swift-orchestrator-postgresql-0"
  "korenet|data-korenet-core-postgresql-0"
)

log() { echo "[$(date '+%H:%M:%S')] $*"; }

# Owner directive (SCRIPTS remediation): destructive storage reclamation has no
# implicit script authority. --apply requires --instruction-id=<id> referencing
# an authenticated human instruction artifact at
# config/scale-control/instructions/<id>.json (action: reclaim) covering every
# PVC below. Validation is delegated to the fail-closed gate script.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [ "$APPLY" = true ]; then
  if [ -z "$INSTRUCTION_ID" ]; then
    echo "ERROR: --apply requires --instruction-id=<SCALE-...> referencing" >&2
    echo "       config/scale-control/instructions/<id>.json (action: reclaim)." >&2
    exit 5
  fi
  command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 required for the scale-control gate." >&2; exit 5; }
  gate_out="$(python3 "$REPO_ROOT/Scripts/scale_instruction_gate.py" "$INSTRUCTION_ID")" \
    || { echo "$gate_out" >&2; echo "ERROR: scale-control instruction refused." >&2; exit 5; }
  gate_action="$(printf '%s' "$gate_out" | python3 -c 'import json,sys; print(json.load(sys.stdin)["action"])')"
  if [ "$gate_action" != "reclaim" ]; then
    echo "ERROR: instruction $INSTRUCTION_ID action '$gate_action' does not authorise 'reclaim'." >&2
    exit 5
  fi
  # Every PVC target must be inside the instruction's scope — fail closed.
  for entry in "${PVCS[@]}"; do
    ns="${entry%%|*}"; pvc="${entry##*|}"
    python3 - "$REPO_ROOT" "$INSTRUCTION_ID" "$ns" "$pvc" <<'PYEOF' || exit 5
import sys
sys.path.insert(0, sys.argv[1] + "/Scripts")
from scale_instruction_gate import (
    ScaleInstructionError, assert_target_allowed, load_instruction,
)
try:
    instruction = load_instruction(sys.argv[2])
    assert_target_allowed(instruction, kind="pvc", namespace=sys.argv[3], name=sys.argv[4])
except ScaleInstructionError as exc:
    print(f"ERROR: scale-control instruction refused: {exc}", file=sys.stderr)
    sys.exit(1)
PYEOF
  done
  log "scale-control instruction $INSTRUCTION_ID verified for all PVC targets"
fi

command -v kubectl >/dev/null 2>&1 || { echo "ERROR: kubectl not found." >&2; exit 3; }
$APPLY && $SNAPSHOT && { command -v az >/dev/null 2>&1 || { echo "ERROR: az not found (needed for snapshots; or pass --no-snapshot)." >&2; exit 4; }; }

log "Mode: $([ "$APPLY" = true ] && echo APPLY || echo DRY-RUN)  Snapshot-first: $SNAPSHOT"
TS="$(date '+%Y%m%d%H%M%S')"
reclaimed=0

for entry in "${PVCS[@]}"; do
  ns="${entry%%|*}"; pvc="${entry##*|}"

  if ! kubectl get pvc "$pvc" -n "$ns" >/dev/null 2>&1; then
    log "SKIP $ns/$pvc — not found (already cleaned up)."
    continue
  fi

  # fail-safe: re-verify nothing is using it right now
  used="$(kubectl describe pvc "$pvc" -n "$ns" 2>/dev/null | awk -F'Used By:' '/Used By:/{print $2}' | tr -d '[:space:]')"
  if [ -n "$used" ] && [ "$used" != "<none>" ]; then
    log "SKIP $ns/$pvc — IN USE by '$used'. Refusing to delete."
    continue
  fi

  pv="$(kubectl get pvc "$pvc" -n "$ns" -o jsonpath='{.spec.volumeName}')"
  disk_id="$(kubectl get pv "$pv" -o jsonpath='{.spec.csi.volumeHandle}' 2>/dev/null || true)"
  cap="$(kubectl get pvc "$pvc" -n "$ns" -o jsonpath='{.status.capacity.storage}')"
  log "ORPHAN $ns/$pvc (pv=$pv, ${cap}) diskId=${disk_id:-<non-csi>}"

  if [ "$APPLY" != true ]; then
    log "  would: snapshot the disk, then 'kubectl delete pvc $pvc -n $ns'"
    continue
  fi

  if [ "$SNAPSHOT" = true ]; then
    if [ -z "$disk_id" ]; then
      log "  WARN: no CSI diskId (cannot az-snapshot). SKIPPING delete for safety. Snapshot manually or pass --no-snapshot."
      continue
    fi
    rg="${SNAPSHOT_RG:-$(echo "$disk_id" | sed -n 's#.*/resourceGroups/\([^/]*\)/.*#\1#p')}"
    snap="orphan-${pvc}-${TS}"
    log "  snapshot -> $snap (rg=$rg)"
    if ! az snapshot create --name "$snap" --resource-group "$rg" --source "$disk_id" --only-show-errors -o none; then
      log "  ERROR: snapshot failed — NOT deleting $ns/$pvc."
      continue
    fi
    log "  snapshot OK: $snap"
  fi

  log "  deleting PVC $ns/$pvc ..."
  kubectl delete pvc "$pvc" -n "$ns"
  reclaimed=$((reclaimed + 1))
done

log "Done. PVCs reclaimed: $reclaimed$([ "$APPLY" != true ] && echo ' (dry-run — nothing deleted)')."
