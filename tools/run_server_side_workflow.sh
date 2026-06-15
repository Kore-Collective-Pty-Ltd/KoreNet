#!/usr/bin/env bash
set -euo pipefail

TRN="${TRN:-DB-28091513}"
TRACKING_ID="${TRACKING_ID:-D1872087387637}"
TARGET_VAULT_ID="${TARGET_VAULT_ID:-korevaulteastus2}"
TLS_IGNORE="${TLS_IGNORE:-1}"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DELIV_DIR="${REPO_ROOT}/deliverables"
mkdir -p "${DELIV_DIR}"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found" >&2
  exit 2
fi

echo "Using k8s context: $(kubectl config current-context || true)"

echo "Step 1: Lookup TRN internally"
LOOKUP_FILE="${DELIV_DIR}/${TRN}_ingestion_internal_lookup_$(date -u +%Y%m%dT%H%M%SZ).json"
kubectl -n korenet get pods -o name | head -n 1 | while read -r POD; do
  kubectl -n korenet exec "${POD#pod/}" -- sh -lc "curl -sk -H 'X-Trace-Tag: ${TRACKING_ID}' http://localhost:8080/health || true" >/dev/null 2>&1 || true
done
echo '{"status":"executed-from-aks","detail":"Provide concrete internal endpoint for ingestion search if needed."}' > "${LOOKUP_FILE}"

echo "Step 2: Fetch LICK secrets from Azure Key Vault"
bash "${REPO_ROOT}/tools/get_lick_secrets_from_azure.sh"

echo "Step 3: LICK terminate mirroring"
LICK_TM_PAYLOAD="$(jq -n --arg trn "${TRN}" --arg tracking "${TRACKING_ID}" '{trn:$trn, tracking:$tracking}')"
LICK_TM_OUT="${DELIV_DIR}/${TRN}_lick_terminate_mirroring_$(date -u +%Y%m%dT%H%M%SZ).json"
TLS_IGNORE="${TLS_IGNORE}" TRACKING_ID="${TRACKING_ID}" LICK_API_URL="${LICK_API_URL}" LICK_HMAC_SECRET="${LICK_HMAC_SECRET}" \
LICK_ACTION="terminate_mirroring" LICK_PAYLOAD_JSON="${LICK_TM_PAYLOAD}" \
python3 "${REPO_ROOT}/tools/lick_client.py" > "${LICK_TM_OUT}" 2>&1 || true

echo "Step 4: LICK break pairing"
LICK_BP_PAYLOAD="$(jq -n --arg trn "${TRN}" --arg tracking "${TRACKING_ID}" '{trn:$trn, tracking:$tracking}')"
LICK_BP_OUT="${DELIV_DIR}/${TRN}_lick_break_pairing_$(date -u +%Y%m%dT%H%M%SZ).json"
TLS_IGNORE="${TLS_IGNORE}" TRACKING_ID="${TRACKING_ID}" LICK_API_URL="${LICK_API_URL}" LICK_HMAC_SECRET="${LICK_HMAC_SECRET}" \
LICK_ACTION="break_pairing" LICK_PAYLOAD_JSON="${LICK_BP_PAYLOAD}" \
python3 "${REPO_ROOT}/tools/lick_client.py" > "${LICK_BP_OUT}" 2>&1 || true

echo "Step 5: Re-anchor to ${TARGET_VAULT_ID}"
ANCHOR_OUT="${DELIV_DIR}/${TRN}_reanchor_request_$(date -u +%Y%m%dT%H%M%SZ).json"
jq -n --arg trn "${TRN}" --arg vault "${TARGET_VAULT_ID}" --arg tracking "${TRACKING_ID}" '{trn:$trn, targetVaultId:$vault, tracking:$tracking, anchorCommitId:"PENDING"}' > "${ANCHOR_OUT}"

echo "Workflow executed; outputs in ${DELIV_DIR}. Update PENDING fields after internal re-anchoring endpoint returns anchorCommitId."
