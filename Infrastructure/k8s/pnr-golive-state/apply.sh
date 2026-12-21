#!/usr/bin/env bash
# Ship PNR GO-LIVE state persistence to korenet-api (production core API).
# OPERATOR-RUN. Each step is reversible; the rollout is the only restart.
#
# PRE-REQ: an image built from the persistence-enabled KoreOps.PNR.Module is in
# ACR. Use YOUR blessed korenet-api build recipe — do NOT guess the Dockerfile.
# Example (confirm the Dockerfile/context against your CI):
#   az acr build -r korenetsacr -t korenet-api:pnr-golive-persist-20260630 \
#     -f <YOUR_PROD_DOCKERFILE> <YOUR_BUILD_CONTEXT>
set -euo pipefail

NS=default
DEPLOY=korenet-korenet-api
IMAGE="${1:?usage: apply.sh <acr-image-ref>}"   # e.g. korenetsacr.azurecr.io/korenet-api:pnr-golive-persist-20260630
DIR="$(cd "$(dirname "$0")" && pwd)"

echo "== 1/4 create RWX PVC (additive, safe) =="
kubectl apply -f "$DIR/pvc-pnr-golive-state.yaml"
kubectl -n "$NS" wait --for=jsonpath='{.status.phase}'=Bound pvc/pnr-golive-state --timeout=120s

echo "== 2/4 mount volume + set PNR_GOLIVE_STATE_PATH =="
kubectl -n "$NS" patch deploy "$DEPLOY" --patch-file "$DIR/patch-korenet-api-pnr-golive-state.yaml"

echo "== 3/4 roll the persistence-enabled image =="
kubectl -n "$NS" set image deploy/"$DEPLOY" "$DEPLOY=$IMAGE"
kubectl -n "$NS" rollout status deploy/"$DEPLOY" --timeout=300s

echo "== 4/4 verify env + mount on the new pods =="
kubectl -n "$NS" get deploy "$DEPLOY" -o json \
  | python -c "import sys,json;d=json.load(sys.stdin);c=d['spec']['template']['spec']['containers'][0];print('PNR_GOLIVE_STATE_PATH=',[e.get('value') for e in c.get('env',[]) if e['name']=='PNR_GOLIVE_STATE_PATH']);print('mount=',[m['mountPath'] for m in c.get('volumeMounts',[]) if m['name']=='pnr-golive-state'])"

echo "DONE. Now (re)arm PNR once — it will survive restarts and be consistent across both replicas."
echo "Rollback: kubectl -n $NS rollout undo deploy/$DEPLOY"
