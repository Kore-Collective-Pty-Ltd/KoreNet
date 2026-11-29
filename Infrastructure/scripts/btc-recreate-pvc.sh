#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NS="${NAMESPACE:-korenet}"
STS_NAME="${STS_NAME:-bitcoin-node}"
LABEL_SELECTOR="${LABEL_SELECTOR:-app.kubernetes.io/name=bitcoin-node}"
PVC_NAME_OVERRIDE="${PVC_NAME:-}"
SC="${STORAGE_CLASS:-managed-csi-premium}"
SIZE="${PVC_SIZE:-16384Gi}"

# --- scale-control gate (owner directive) ---------------------------------
# This script scales the statefulset to 0 before recreating its PVC — a
# scale-down path that must cite an authenticated human instruction artifact:
# config/scale-control/instructions/<KORENET_SCALE_INSTRUCTION_ID>.json.
: "${KORENET_SCALE_INSTRUCTION_ID:?set KORENET_SCALE_INSTRUCTION_ID to a valid sdi instruction id}"
python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/Scripts/scale_instruction_gate.py" "$KORENET_SCALE_INSTRUCTION_ID" >/dev/null
# --------------------------------------------------------------------------

kubectl get ns "$NS" >/dev/null 2>&1

EXISTS_STS="$(kubectl -n "$NS" get sts "$STS_NAME" -o name 2>/dev/null || true)"
if [[ -z "$EXISTS_STS" ]]; then
  echo "statefulset not found: $STS_NAME in $NS"
  exit 1
fi

kubectl -n "$NS" scale sts/"$STS_NAME" --replicas=0
kubectl -n "$NS" rollout status sts/"$STS_NAME" --timeout=180s || true

PVC_LIST="$(kubectl -n "$NS" get pvc -l "$LABEL_SELECTOR" -o name 2>/dev/null || true)"
if [[ -z "$PVC_LIST" && -n "$PVC_NAME_OVERRIDE" ]]; then
  PVC_LIST="pvc/$PVC_NAME_OVERRIDE"
fi
for p in $PVC_LIST; do
  kubectl -n "$NS" delete "$p" --wait=true || true
done

PATCH="$(jq -n --arg sc "$SC" --arg size "$SIZE" '{
  spec:{
    volumeClaimTemplates: (.spec.volumeClaimTemplates | map(.spec.storageClassName=$sc | .spec.resources.requests.storage=$size))
  }
}')"
kubectl -n "$NS" patch sts "$STS_NAME" --type merge -p "$PATCH"

kubectl -n "$NS" scale sts/"$STS_NAME" --replicas=1

for i in {1..90}; do
  PHASE="$(kubectl -n "$NS" get pvc -l "$LABEL_SELECTOR" -o jsonpath='{.items[0].status.phase}' 2>/dev/null || true)"
  SCLASS="$(kubectl -n "$NS" get pvc -l "$LABEL_SELECTOR" -o jsonpath='{.items[0].spec.storageClassName}' 2>/dev/null || true)"
  CAP="$(kubectl -n "$NS" get pvc -l "$LABEL_SELECTOR" -o jsonpath='{.items[0].status.capacity.storage}' 2>/dev/null || true)"
  if [[ "$PHASE" == "Bound" && "$SCLASS" == "$SC" ]]; then
    break
  fi
  sleep 10
done

kubectl -n "$NS" get pvc -l "$LABEL_SELECTOR" -o wide || true
kubectl -n "$NS" rollout status sts/"$STS_NAME" --timeout=15m || true
kubectl -n "$NS" get pods -l "$LABEL_SELECTOR" -o wide || true
