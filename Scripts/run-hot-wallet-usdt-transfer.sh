#!/usr/bin/env bash
# Deploy and run the 10k USDT ERC-20 hot-wallet transfer job on AKS.
set -euo pipefail

NAMESPACE="${NAMESPACE:-korenet}"
JOB_SUFFIX="${JOB_SUFFIX:-20260617}"
USDT_AMOUNT="${USDT_AMOUNT:-10000}"
HOT_WALLET="${HOT_WALLET:-0x983c50c743772F177C11c60dAD16832314FE9EBe}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
CLUSTER="${CLUSTER:-akskoreneet}"
JOB="hot-wallet-usdt-transfer-${JOB_SUFFIX}"

log() { echo "[hot-wallet-usdt] $*"; }

if ! command -v az >/dev/null; then
  log "ERROR: az CLI not found. Install Azure CLI first."
  exit 1
fi
if ! command -v kubectl >/dev/null; then
  log "ERROR: kubectl not found."
  exit 1
fi
if ! command -v kubelogin >/dev/null; then
  log "WARN: kubelogin not found; install via Scripts/install-kubelogin.sh"
fi

log "Azure login required if not already authenticated."
az account show >/dev/null 2>&1 || az login

log "Fetching AKS credentials for ${CLUSTER} (${RESOURCE_GROUP})..."
az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing

if command -v kubelogin >/dev/null; then
  kubelogin convert-kubeconfig -l azurecli
fi

log "Creating script bundle configmap..."
kubectl create configmap hot-wallet-usdt-transfer-bundle -n "${NAMESPACE}" \
  --from-file=execute_hot_wallet_usdt_transfer.py=scripts/execute_hot_wallet_usdt_transfer.py \
  --from-file=probe_hot_wallet_treasury_preflight.py=scripts/probe_hot_wallet_treasury_preflight.py \
  --dry-run=client -o yaml | kubectl apply -f -

log "Applying job ${JOB} amount=${USDT_AMOUNT} wallet=${HOT_WALLET}..."
kubectl delete job "${JOB}" -n "${NAMESPACE}" --ignore-not-found
sed \
  -e "s/hot-wallet-usdt-transfer-20260617/${JOB}/" \
  -e "s/value: \"10000\"/value: \"${USDT_AMOUNT}\"/" \
  -e "s/value: \"0x983c50c743772F177C11c60dAD16832314FE9EBe\"/value: \"${HOT_WALLET}\"/" \
  deploy/k8s/jobs/hot-wallet-usdt-transfer-job.yaml | kubectl apply -f -

log "Waiting for job completion..."
kubectl wait --for=condition=complete "job/${JOB}" -n "${NAMESPACE}" --timeout=1800s
kubectl logs -n "${NAMESPACE}" -l "job-name=${JOB}" --tail=200
