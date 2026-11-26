#!/usr/bin/env bash
# Deploy and run the 10k USDT ERC-20 hot-wallet transfer job on AKS.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

NAMESPACE="${NAMESPACE:-korenet}"
JOB_SUFFIX="${JOB_SUFFIX:-20260617}"
USDT_AMOUNT="${USDT_AMOUNT:-10000}"
HOT_WALLET="${HOT_WALLET:-0x983c50c743772F177C11c60dAD16832314FE9EBe}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
CLUSTER="${CLUSTER:-akskoreneet}"
VAULT_NAME="${VAULT_NAME:-koreconfigsa}"
JOB="hot-wallet-usdt-transfer-${JOB_SUFFIX}"
RUNTIME_SECRET="hot-wallet-transfer-runtime"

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

log "Syncing runtime secret from Key Vault..."
ETH_KEY="$(az keyvault secret show --vault-name "${VAULT_NAME}" --name ETHEREUM-PRIVATE-KEY --query value -o tsv | tr -d '\r\n')"
HOT_KEY="$(az keyvault secret show --vault-name "${VAULT_NAME}" --name KORENET-HOT-WALLET-KEY --query value -o tsv | tr -d '\r\n')"
if [[ -z "${ETH_KEY}" || "${ETH_KEY}" == "0x0" || "${#ETH_KEY}" -lt 32 ]]; then
  log "ERROR: ETHEREUM-PRIVATE-KEY missing or placeholder in ${VAULT_NAME}"
  exit 1
fi
if [[ -z "${HOT_KEY}" ]]; then
  log "WARN: KORENET-HOT-WALLET-KEY not found; on-chain fallback uses treasury key only"
fi
JWT_SECRET="$(kubectl get secret korenet-secrets -n "${NAMESPACE}" -o jsonpath='{.data.jwt-secret}' 2>/dev/null | base64 -d || true)"
if [[ -z "${JWT_SECRET}" ]]; then
  JWT_SECRET="$(kubectl get secret korenet-secrets -n "${NAMESPACE}" -o jsonpath='{.data.JWT__SecretKey}' 2>/dev/null | base64 -d || true)"
fi
if [[ -z "${JWT_SECRET}" ]]; then
  log "ERROR: jwt-secret not found in korenet-secrets"
  exit 1
fi
kubectl create secret generic "${RUNTIME_SECRET}" -n "${NAMESPACE}" \
  --from-literal=ETHEREUM_PRIVATE_KEY="${ETH_KEY}" \
  --from-literal=KORENET_HOT_WALLET_KEY="${HOT_KEY:-${ETH_KEY}}" \
  --from-literal=jwt-secret="${JWT_SECRET}" \
  --dry-run=client -o yaml | kubectl apply -f -

log "Creating script bundle configmap..."
kubectl delete configmap hot-wallet-usdt-transfer-bundle -n "${NAMESPACE}" --ignore-not-found
kubectl create configmap hot-wallet-usdt-transfer-bundle -n "${NAMESPACE}" \
  --from-file=execute_hot_wallet_usdt_transfer.py=Scripts/execute_hot_wallet_usdt_transfer.py \
  --from-file=probe_hot_wallet_treasury_preflight.py=Scripts/probe_hot_wallet_treasury_preflight.py \
  --dry-run=client -o yaml | kubectl apply -f -

log "Applying job ${JOB} amount=${USDT_AMOUNT} wallet=${HOT_WALLET}..."
# Idempotency guard (SCRIPTS remediation item C): a completed transfer job for
# this JOB_SUFFIX must never be re-executed. Refuse to delete/re-create a job
# that already succeeded — a second run would double-send the USDT transfer.
job_state="$(kubectl get job "${JOB}" -n "${NAMESPACE}" -o jsonpath='{.status.conditions[?(@.type=="Complete")].status}' 2>/dev/null || true)"
if [[ "${job_state}" == "True" ]]; then
  log "ERROR: job ${JOB} already completed — refusing re-execution (idempotency)."
  log "       If a new transfer is intended, set a new JOB_SUFFIX."
  exit 6
fi
kubectl delete job "${JOB}" -n "${NAMESPACE}" --ignore-not-found
sed \
  -e "s/hot-wallet-usdt-transfer-20260617/${JOB}/" \
  -e "s/value: \"10000\"/value: \"${USDT_AMOUNT}\"/" \
  -e "s/value: \"0x983c50c743772F177C11c60dAD16832314FE9EBe\"/value: \"${HOT_WALLET}\"/" \
  deploy/k8s/jobs/hot-wallet-usdt-transfer-job.yaml | kubectl apply -f -

log "Waiting for job completion..."
kubectl wait --for=condition=complete "job/${JOB}" -n "${NAMESPACE}" --timeout=1800s
kubectl logs -n "${NAMESPACE}" -l "job-name=${JOB}" --tail=200
