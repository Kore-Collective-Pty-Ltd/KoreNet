#!/usr/bin/env bash

set -eo pipefail
IFS=$'\n\t'

SETTLEMENT_FILE="${1:-}"
shift || true

if [[ -z "$SETTLEMENT_FILE" || ! -f "$SETTLEMENT_FILE" ]]; then
  echo "ERROR: Provide path to settlement JSON file as first argument."
  exit 2
fi

KOREIDS=("$@")
if [[ ${#KOREIDS[@]} -eq 0 ]]; then
  echo "No KoreIDs supplied — extracting up to 6 KoreIDs from ${SETTLEMENT_FILE}"
  mapfile -t KOREIDS < <(jq -r '.transactions[].koreid' "${SETTLEMENT_FILE}" | head -n 6)
fi

if [[ ${#KOREIDS[@]} -eq 0 ]]; then
  echo "ERROR: No KoreIDs found or provided."
  exit 2
fi

OUTDIR="./kore_push_$(date +%Y%m%d_%H%M%S)"
LOGDIR="${OUTDIR}/logs"
ACKDIR="${OUTDIR}/acks"
PROOFDIR="${OUTDIR}/proof_of_settlement"
DRYRUN_MODE="prod-dryrun"
LIVE_MODE="prod"

KORECTL_BIN="${KORECTL_BIN:-korectl}"              # path to korectl
KUBE_NAMESPACE="${KUBE_NAMESPACE:-korenet}"
KOREROUTER_DEPLOY="${KOREROUTER_DEPLOY:-deployment/korerouter-prod}"
KORENET_API_DEPLOY="${KORENET_API_DEPLOY:-deployment/korenet-api-prod}"
CONNECTOR_DEPLOYS="${CONNECTOR_DEPLOYS:-deployment/korenet-connector-swift deployment/korenet-connector-rtgs}" 
VAULT_ID="${VAULT_ID:-<VAULT_ID_PLACEHOLDER>}"     # used by emergency lock
VAULT_LOCK_CMD="${VAULT_LOCK_CMD:-korectl vault lock}" # or replace with your vault lock command

DRYRUN_WAIT_SEC=10            # wait after dry run submit to allow logs to appear
LIVE_WAIT_SEC=15              # wait after live submit to allow ack propagation
LOG_TAIL_LINES=500
ACK_SEARCH_WINDOW=300         # seconds to search logs for ACKs after submit
KUBECTL_LOG_SINCE="600s"      # get logs since X for kore router/connector
RECONCILE_CMD="${RECONCILE_CMD:-korectl reconcile --file}" # add --external-acks later

mkdir -p "${OUTDIR}" "${LOGDIR}" "${ACKDIR}" "${PROOFDIR}"

timestamp() { date -u +"%Y-%m-%dT%H:%M:%SZ"; }
uuid() { cat /proc/sys/kernel/random/uuid; }

log() { echo "$(timestamp) | $*"; }

fatal() {
  echo "FATAL: $*"
  exit 1
}

capture_k8s_logs() {
  local name=$1
  local outfile=$2
  log "Capturing logs for ${name} -> ${outfile}"
  kubectl logs -n "${KUBE_NAMESPACE}" ${name} --since=${KUBECTL_LOG_SINCE} --tail=${LOG_TAIL_LINES} > "${outfile}" 2>&1 || true
}

extract_transformer_output() {
  local logfile=$1
  local outfile=$2
  grep -E "OUTBOUND: MT|OUTBOUND: pacs|transformer:iso20022|Final ISO20022" "${logfile}" -n -A5 -B5 > "${outfile}" || true
}

search_for_ack_in_logs() {
  local logs_file=$1
  grep -E "ACK_RECEIVED|SWIFT_STATUS=ACCEPTED|MT199|MT900|MT910|pacs.002|camt.053|bank_message_id|bank_msg_id|bank-assigned-id|ACK" "${logs_file}" -n || true
}

vault_lock_emergency() {
  local koreids_csv="$1"
  log ">>> EMERGENCY: Locking vault ${VAULT_ID} for KoreIDs: ${koreids_csv}"
  set +e
  ${VAULT_LOCK_CMD} --vault-id "${VAULT_ID}" --reason "Emergency rollback via script" --koreids "${koreids_csv}" > "${OUTDIR}/vault_lock_$(date +%s).json" 2>&1
  local rc=$?
  set -e
  if [[ $rc -ne 0 ]]; then
    log "Vault lock command failed (rc=$rc). Please run manual lock and notify Ops."
  else
    log "Vault lock executed; see ${OUTDIR}/vault_lock_*.json"
  fi
}

log "Starting preflight checks..."
log "Namespace: ${KUBE_NAMESPACE}"
log "KoreIDs: ${KOREIDS[*]}"

if ! kubectl get ns "${KUBE_NAMESPACE}" > /dev/null 2>&1; then
  fatal "Kubernetes namespace ${KUBE_NAMESPACE} not found or kubectl not configured"
fi

if ! command -v "${KORECTL_BIN}" > /dev/null 2>&1; then
  fatal "korectl binary not found at '${KORECTL_BIN}' (or not in PATH). Install or set KORECTL_BIN env."
fi

if ! kubectl get "${KOREROUTER_DEPLOY}" -n "${KUBE_NAMESPACE}" > /dev/null 2>&1; then
  log "WARNING: ${KOREROUTER_DEPLOY} not found. Please ensure router is deployed."
fi

if ! kubectl get "${KORENET_API_DEPLOY}" -n "${KUBE_NAMESPACE}" > /dev/null 2>&1; then
  log "WARNING: ${KORENET_API_DEPLOY} not found. Please ensure korenet-api-prod is deployed."
fi

log "Reminder: ensure snapshots/backups of KoreVault and KoreGL are taken BEFORE proceeding."

log "=== PHASE 1: DRY-RUN (mode=${DRYRUN_MODE}) ==="

DRYRUN_IDS=()
for koreid in "${KOREIDS[@]}"; do
  idempotency_key="dryrun-$(date +%s)-$(uuid)"
  outbase="${OUTDIR}/dryrun_${koreid}"
  mkdir -p "${outbase}"
  log "Submitting dry-run for ${koreid} with idempotency ${idempotency_key}"
  set +e
  ${KORECTL_BIN} resubmit --file "${SETTLEMENT_FILE}" --koreids "${koreid}" --mode "${DRYRUN_MODE}" --idempotency-key "${idempotency_key}" > "${outbase}/resubmit_stdout.log" 2> "${outbase}/resubmit_stderr.log"
  rc=$?
  set -e
  if [[ $rc -ne 0 ]]; then
    log "Dry-run submit failed for ${koreid} (rc=${rc}). See ${outbase}/resubmit_stderr.log"
    capture_k8s_logs "${KOREROUTER_DEPLOY}" "${outbase}/korerouter.log"
    for c in ${CONNECTOR_DEPLOYS}; do
      capture_k8s_logs "${c}" "${outbase}/connector_${c// /_}.log"
    done
    log "Continuing to next KoreID (dry-run failed)"
    continue
  fi
  sleep "${DRYRUN_WAIT_SEC}"

  capture_k8s_logs "${KOREROUTER_DEPLOY}" "${outbase}/korerouter.log"
  for c in ${CONNECTOR_DEPLOYS}; do
    capture_k8s_logs "${c}" "${outbase}/connector_${c// /_}.log"
  done

  extract_transformer_output "${outbase}/korerouter.log" "${outbase}/transformer_output.log"

  if grep -q -E "OUTBOUND: MT|OUTBOUND: pacs|Final ISO20022|MT103 assembled|OUTBOUND: message_id" "${outbase}/transformer_output.log"; then
    log "Dry-run for ${koreid} appears to have produced outbound message(s)."
    DRYRUN_IDS+=("${koreid}")
  else
    log "No outbound transform found in dry-run for ${koreid}; inspect ${outbase}/transformer_output.log"
  fi
done

log "Dry-run completed. Successful dry-run KoreIDs: ${DRYRUN_IDS[*]:-<none>}"

if [[ ${#DRYRUN_IDS[@]} -eq 0 ]]; then
  fatal "No KoreIDs passed dry-run inspection. Fix transformers/connectors before live push."
fi

log "Proceeding to LIVE push for the following KoreIDs: ${DRYRUN_IDS[*]}"

log "=== PHASE 2: LIVE PUSH (mode=${LIVE_MODE}) ==="

LIVE_PASSED=()
LIVE_FAILED=()

for koreid in "${DRYRUN_IDS[@]}"; do
  idempotency_key="prod-push-$(date +%s)-$(uuid)"
  outbase="${OUTDIR}/live_${koreid}"
  mkdir -p "${outbase}"
  log "Submitting LIVE push for ${koreid} with idempotency ${idempotency_key}"
  set +e
  ${KORECTL_BIN} resubmit --file "${SETTLEMENT_FILE}" --koreids "${koreid}" --mode "${LIVE_MODE}" --idempotency-key "${idempotency_key}" > "${outbase}/resubmit_stdout.log" 2> "${outbase}/resubmit_stderr.log"
  rc=$?
  set -e
  if [[ $rc -ne 0 ]]; then
    log "Live submit failed for ${koreid} (rc=${rc}). See ${outbase}/resubmit_stderr.log"
    capture_k8s_logs "${KOREROUTER_DEPLOY}" "${outbase}/korerouter.log"
    for c in ${CONNECTOR_DEPLOYS}; do
      capture_k8s_logs "${c}" "${outbase}/connector_${c// /_}.log"
    done
    LIVE_FAILED+=("${koreid}")
    continue
  fi

  log "Waiting ${LIVE_WAIT_SEC}s for ACKs to propagate..."
  sleep "${LIVE_WAIT_SEC}"

  capture_k8s_logs "${KOREROUTER_DEPLOY}" "${outbase}/korerouter.log"
  for c in ${CONNECTOR_DEPLOYS}; do
    capture_k8s_logs "${c}" "${outbase}/connector_${c// /_}.log"
  done

  search_for_ack_in_logs "${outbase}/korerouter.log" > "${outbase}/korerouter_ack_sniff.log" || true
  for c in ${CONNECTOR_DEPLOYS}; do
    search_for_ack_in_logs "${outbase}/connector_${c// /_}.log" > "${outbase}/connector_${c// /_}_ack_sniff.log" || true
  done

  bank_msg_id=$(jq -r --arg KOREID "$koreid" '.transactions[] | select(.koreid==$KOREID) | .bank_msg_id // empty' "${SETTLEMENT_FILE}" | head -n1 || true)
  if [[ -z "$bank_msg_id" ]]; then
    bank_msg_id=$(grep -Eo "SWIFT-[A-Za-z0-9-]{8,}|bank_message_id[:=]?[\"']?[A-Za-z0-9-:_]+" "${outbase}/korerouter_ack_sniff.log" | head -n1 || true)
  fi

  if grep -qiE "ACCEPTED|SETTLED|MT910|MT900|MT199|pacs.002|camt.053" "${outbase}/korerouter_ack_sniff.log" || [[ -n "$bank_msg_id" ]]; then
    log "Live push for ${koreid} shows ACK or bank message id: ${bank_msg_id:-<found in logs>}"
    echo "{\"koreid\":\"${koreid}\",\"bank_msg_id\":\"${bank_msg_id:-<found in logs>}\",\"status\":\"ack_sniffed\",\"time\":\"$(timestamp)\"}" > "${ACKDIR}/${koreid}_ack.json"
    LIVE_PASSED+=("${koreid}")
  else
    log "No clear ACK for ${koreid} in logs. Marking for manual follow-up. See ${outbase}/korerouter_ack_sniff.log"
    echo "{\"koreid\":\"${koreid}\",\"bank_msg_id\":\"\",\"status\":\"no_ack_sniffed\",\"time\":\"$(timestamp)\"}" > "${ACKDIR}/${koreid}_ack.json"
    LIVE_FAILED+=("${koreid}")
  fi

  jq -n --arg koreid "$koreid" --arg kore_push_time "$(timestamp)" --arg bank_msg_id "${bank_msg_id:-}" \
     '{koreid:$koreid, kore_push_time:$kore_push_time, bank_msg_id:$bank_msg_id, assets:[], bank_acks:[]}' > "${PROOFDIR}/${koreid}_proof.json"
done

log "Live push done. Passed: ${LIVE_PASSED[*]:-<none>}, Failed/pending: ${LIVE_FAILED[*]:-<none>}"

log "=== PHASE 3: RECONCILIATION & PROOF BUNDLE ==="
ACKS_CONSOLIDATED="${OUTDIR}/consolidated_bank_acks.json"
jq -s 'map(.)' ${ACKDIR}/*.json > "${ACKS_CONSOLIDATED}" || echo "[]" > "${ACKS_CONSOLIDATED}"

log "Running reconciliation job..."
set +e
${RECONCILE_CMD} "${SETTLEMENT_FILE}" --external-acks "${ACKS_CONSOLIDATED}" > "${OUTDIR}/reconcile_stdout.log" 2> "${OUTDIR}/reconcile_stderr.log"
rc=$?
set -e
if [[ $rc -ne 0 ]]; then
  log "Reconciliation returned non-zero (rc=${rc}). Check ${OUTDIR}/reconcile_stderr.log"
else
  log "Reconciliation finished; see ${OUTDIR}/reconcile_stdout.log"
fi

for f in "${ACKDIR}"/*_ack.json; do
  koreid=$(jq -r '.koreid' "${f}")
  if [[ -z "$koreid" || "$koreid" == "null" ]]; then continue; fi
  prooffile="${PROOFDIR}/${koreid}_proof.json"
  if [[ ! -f "${prooffile}" ]]; then
    jq -n --arg koreid "$koreid" --arg time "$(timestamp)" '{koreid:$koreid, kore_push_time:$time, bank_msg_id:"", assets:[], bank_acks:[]}' > "${prooffile}"
  fi
  ackjson=$(cat "${f}")
  jq --argfile ack <(echo "${ackjson}") '.bank_acks += [$ack]' "${prooffile}" > "${prooffile}.tmp" && mv "${prooffile}.tmp" "${prooffile}"
  jq --arg router_log "$(realpath ${OUTDIR}/live_${koreid}/korerouter.log 2>/dev/null || echo "")" '.assets += [{"router_log":$router_log}]' "${prooffile}" > "${prooffile}.tmp" && mv "${prooffile}.tmp" "${prooffile}"
done

log "Proof of settlement files created under ${PROOFDIR}"

cat <<EOF > "${OUTDIR}/SUMMARY.txt"
Kore push run summary
Time: $(timestamp)
Settlement file: ${SETTLEMENT_FILE}
Processed KoreIDs: ${KOREIDS[*]}
Dry-run passed: ${DRYRUN_IDS[*]:-<none>}
Live passed: ${LIVE_PASSED[*]:-<none>}
Live failed/pending: ${LIVE_FAILED[*]:-<none>}
Logs and artifacts: ${OUTDIR}
Reconcile stdout: ${OUTDIR}/reconcile_stdout.log
Reconcile stderr: ${OUTDIR}/reconcile_stderr.log
EOF

log "Run complete. Artifacts directory: ${OUTDIR}"
log "IMPORTANT: Manually verify bank GLs, attach bank statements (MT910 / camt.053 / pacs.002) to the proofs, and escalate any non-ACKed KoreIDs to bank ops with the koreid & outbound message id."

if [[ ${#LIVE_FAILED[@]} -gt 0 ]]; then
  log "WARNING: ${#LIVE_FAILED[@]} KoreID(s) did not receive clear ACKs: ${LIVE_FAILED[*]}"
  echo "If this is critical, you may lock the vault immediately with the vault_lock_emergency helper in this script."
  echo "Example to run NOW (manual action):"
  echo "  ${0}  # run script with env set; or call vault_lock_emergency '<comma-separated-koreids>' from an interactive shell"
  echo
  echo "To auto-lock now, uncomment the vault_lock_emergency call in the script (be cautious)."
fi

exit 0
