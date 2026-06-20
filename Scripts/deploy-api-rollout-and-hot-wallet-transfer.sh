#!/usr/bin/env bash
# Phase 1: roll out KoreNet.API so /api/Transfer hits .NET (unified-api-rollout.yaml).
# Phase 2: run treasury preflight + optional hot-wallet USDT transfer job.
set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
CLUSTER="${CLUSTER:-akskoreneet}"
NAMESPACE="${NAMESPACE:-korenet}"
USDT_AMOUNT="${USDT_AMOUNT:-10000}"
HOT_WALLET="${HOT_WALLET:-0x983c50c743772F177C11c60dAD16832314FE9EBe}"
SKIP_API_DEPLOY="${SKIP_API_DEPLOY:-false}"
SKIP_TRANSFER="${SKIP_TRANSFER:-false}"
IMAGE_TAG="${IMAGE_TAG:-}"

log() { echo "[deploy+transfer] $*"; }

if ! command -v az >/dev/null; then
  log "ERROR: az CLI required"
  exit 1
fi
if ! command -v kubectl >/dev/null; then
  log "ERROR: kubectl required"
  exit 1
fi

az account show >/dev/null 2>&1 || az login

if [[ "${SKIP_API_DEPLOY}" != "true" ]]; then
  log "Phase 1: trigger KoreNet.API go-live (includes config/api/unified-api-rollout.yaml in image)"
  if [[ -x Scripts/trigger-ado-go-live-korenet-api.sh ]]; then
    if [[ -n "${IMAGE_TAG}" ]]; then
      SKIP_BUILD=true IMAGE_TAG="${IMAGE_TAG}" Scripts/trigger-ado-go-live-korenet-api.sh
    else
      Scripts/trigger-ado-go-live-korenet-api.sh
    fi
  else
    log "WARN: Scripts/trigger-ado-go-live-korenet-api.sh not found."
    log "Queue ADO pipeline korenet-api-go-live-deploy after merging this PR."
  fi
else
  log "Phase 1 skipped (SKIP_API_DEPLOY=true)"
fi

log "Fetching AKS credentials..."
az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
if command -v kubelogin >/dev/null; then
  kubelogin convert-kubeconfig -l azurecli
fi

log "Phase 1b: verify /api/Transfer is not FastAPI 502"
INTERNAL_API="http://korenet-akskoreneet-korenet-api.${NAMESPACE}.svc.cluster.local:8080"
PROBE=$(kubectl run transfer-route-probe-$RANDOM -n "${NAMESPACE}" --rm -i --restart=Never \
  --image=curlimages/curl:8.5.0 --command -- \
  curl -s -o /dev/null -w "%{http_code}" -X POST "${INTERNAL_API}/api/Transfer/liquidity-bridge-crypto-transfer" \
  -H "Content-Type: application/json" -d '{}' || true)
log "liquidity-bridge probe HTTP status: ${PROBE} (expect 401/400 from .NET, not 502)"

log "Phase 2: treasury preflight"
kubectl create configmap hot-wallet-usdt-transfer-bundle -n "${NAMESPACE}" \
  --from-file=execute_hot_wallet_usdt_transfer.py=scripts/execute_hot_wallet_usdt_transfer.py \
  --from-file=probe_hot_wallet_treasury_preflight.py=scripts/probe_hot_wallet_treasury_preflight.py \
  --dry-run=client -o yaml | kubectl apply -f -

PREFLIGHT_JOB="hot-wallet-treasury-preflight-$(date +%Y%m%d%H%M%S)"
cat <<EOF | kubectl apply -f -
apiVersion: batch/v1
kind: Job
metadata:
  name: ${PREFLIGHT_JOB}
  namespace: ${NAMESPACE}
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: preflight
          image: python:3.12-slim
          command:
            - /bin/sh
            - -c
            - |
              pip install --no-cache-dir web3 >/dev/null
              python -u /bundle/probe_hot_wallet_treasury_preflight.py
          env:
            - name: USDT_AMOUNT
              value: "${USDT_AMOUNT}"
            - name: ETH_RPC_URL
              value: "https://ethereum-rpc.publicnode.com"
            - name: SWAP_PRIVATE_KEY
              valueFrom:
                secretKeyRef:
                  name: korenet-secrets
                  key: ETHEREUM_PRIVATE_KEY
            - name: ETHEREUM_PRIVATE_KEY
              valueFrom:
                secretKeyRef:
                  name: korenet-secrets
                  key: ETHEREUM_PRIVATE_KEY
                  optional: true
          volumeMounts:
            - name: bundle
              mountPath: /bundle
              readOnly: true
      volumes:
        - name: bundle
          configMap:
            name: hot-wallet-usdt-transfer-bundle
EOF

kubectl wait --for=condition=complete "job/${PREFLIGHT_JOB}" -n "${NAMESPACE}" --timeout=600s || true
kubectl logs -n "${NAMESPACE}" -l "job-name=${PREFLIGHT_JOB}" --tail=300 || true

if [[ "${SKIP_TRANSFER}" == "true" ]]; then
  log "Phase 3 skipped (SKIP_TRANSFER=true)"
  exit 0
fi

log "Phase 3: hot-wallet USDT transfer job"
USDT_AMOUNT="${USDT_AMOUNT}" HOT_WALLET="${HOT_WALLET}" bash Scripts/run-hot-wallet-usdt-transfer.sh
