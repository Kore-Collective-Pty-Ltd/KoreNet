#!/bin/bash
# MANUAL-ONLY rollback for the nostro-clearance SA deployment.
#
# This script performs a DESTRUCTIVE database restore (pg_restore --clean)
# against the reconciliation database. It must never be run by automation,
# cron, or an agent. Operator-run only, after the standard rollback steps
# in README.md (feature flag off, CronJobs suspended) have been attempted.
#
# Usage: ./rollback.sh <snapshot_id>
set -e

NAMESPACE="korenet"
DB_NAME="nostro_recon_za"
SNAPSHOT_DIR="/backups/nostro_snapshots"

RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

SNAP="$1"
if [ -z "$SNAP" ]; then
    echo "snapshot_id required. Usage: ./rollback.sh <snapshot_id>"
    exit 1
fi

if [ ! -f "${SNAPSHOT_DIR}/${SNAP}.dump" ]; then
    echo -e "${RED}Snapshot not found: ${SNAPSHOT_DIR}/${SNAP}.dump${NC}"
    exit 1
fi

echo -e "${YELLOW}WARNING: This will DESTROY current data in '${DB_NAME}' and restore"
echo -e "from snapshot '${SNAP}'. This operation is irreversible.${NC}"
echo ""
echo "Standard rollback (non-destructive) should be tried FIRST:"
echo "  kubectl patch cronjob nostro-reconcile-za -n ${NAMESPACE} -p '{\"spec\":{\"suspend\":true}}'"
echo "  kubectl patch cronjob fx-auto-release-za -n ${NAMESPACE} -p '{\"spec\":{\"suspend\":true}}'"
echo "  kubectl patch cronjob nostro-stuck-retry -n ${NAMESPACE} -p '{\"spec\":{\"suspend\":true}}'"
echo ""
read -r -p "Type RESTORE ${SNAP} to confirm destructive restore: " CONFIRM
if [ "$CONFIRM" != "RESTORE ${SNAP}" ]; then
    echo "Aborted. No changes made."
    exit 1
fi

# Suspend CronJobs first so no reconcile/write traffic races the restore.
# Scale-control gate (owner directive): suspending scheduled workloads is a
# scale-down path — it must cite an authenticated human instruction artifact
# at config/scale-control/instructions/<KORENET_SCALE_INSTRUCTION_ID>.json.
: "${KORENET_SCALE_INSTRUCTION_ID:?set KORENET_SCALE_INSTRUCTION_ID to a valid sdi instruction id}"
python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/Scripts/scale_instruction_gate.py" "$KORENET_SCALE_INSTRUCTION_ID" >/dev/null
kubectl patch cronjob nostro-reconcile-za -n "$NAMESPACE" -p '{"spec":{"suspend":true}}' || true
kubectl patch cronjob fx-auto-release-za -n "$NAMESPACE" -p '{"spec":{"suspend":true}}' || true
kubectl patch cronjob nostro-stuck-retry -n "$NAMESPACE" -p '{"spec":{"suspend":true}}' || true

pg_restore --clean --no-owner -d "$DB_NAME" "${SNAPSHOT_DIR}/${SNAP}.dump"

kubectl rollout restart deployment/nostro-recon -n "$NAMESPACE" || true
kubectl rollout restart deployment/fx-monitor -n "$NAMESPACE" || true

echo "Rollback completed for snapshot: ${SNAP}"
echo "Verify drift before resuming:"
echo "  SELECT count(*) FROM nostro_audit_logs WHERE created_at >= '<PATCH_START>';"
