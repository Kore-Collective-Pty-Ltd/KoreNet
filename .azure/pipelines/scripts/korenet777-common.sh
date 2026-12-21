#!/usr/bin/env bash
# KoreNet 7.7.7 multi-site install - shared deploy/verify helpers.
# Sourced by azure-pipelines-korenet-777 stage steps. Requires: az, kubectl, curl, jq.
set -euo pipefail

AKS_RESOURCE_GROUP="${AKS_RESOURCE_GROUP:-korenetprod}"
AKS_CLUSTER="${AKS_CLUSTER:-akskoreneet}"
RECEIPTS_DIR="${RECEIPTS_DIR:-receipts}"
mkdir -p "${RECEIPTS_DIR}"

connect_aks() {
  # RBAC user credentials (the WIF service connection is not cluster-admin;
  # --admin is a valueless flag, never pass false to it). The cluster is
  # AAD-managed, so kubectl needs kubelogin: install it and convert the
  # kubeconfig to the azurecli token flow (AzureCLI@2 already did az login).
  if ! command -v kubelogin >/dev/null 2>&1; then
    az aks install-cli --only-show-errors >/dev/null 2>&1 || true
  fi
  export PATH="${PATH}:${HOME}/.azure/bin:/usr/local/bin"
  az aks get-credentials --resource-group "${AKS_RESOURCE_GROUP}" --name "${AKS_CLUSTER}" --overwrite-existing >/dev/null
  kubelogin convert-kubeconfig -l azurecli
  kubectl config current-context
}

receipt_site_name() {
  if [[ -n "${SITE_NAME:-}" ]]; then
    echo "${SITE_NAME^^}"
    return 0
  fi
  case "${SYSTEM_STAGENAME:-}" in
    DeployFoundation) echo FOUNDATION ;;
    DeployNCD) echo NCD ;;
    DeployCard) echo CARD ;;
    DeployKCM1) echo KCM1 ;;
    DeployKCM2) echo KCM2 ;;
    DeployCRM) echo CRM ;;
    *) echo "${SITE:-UNKNOWN}" | tr '[:lower:]' '[:upper:]' ;;
  esac
}

# write_deployment_execution_receipt <namespace> <kind> <name> <snapshot-json> <rollout-status> [readback-only]
# Writes the structured execution receipt consumed by Scripts/collect_runtime_receipts.py.
write_deployment_execution_receipt() {
  local ns="$1" kind="$2" name="$3" snapshot="$4" rollout_status="$5" readback_only="${6:-false}"
  local output="${RECEIPTS_DIR}/${ns}-${kind}-${name}-execution-receipt.json"
  local extra_args=()
  if [[ "${readback_only}" == "true" ]]; then
    extra_args+=(--readback-only)
  fi
  python3 Scripts/write_deployment_execution_receipt.py \
    --workload-json "${snapshot}" \
    --output "${output}" \
    --site "$(receipt_site_name)" \
    --namespace "${ns}" \
    --kind "${kind}" \
    --name "${name}" \
    --correlation-id "${CORRELATION_ID:-}" \
    --rollout-status "${rollout_status}" \
    "${extra_args[@]}"
}

# rollout_workload <namespace> <kind:deploy|sts> <name>
# Restarts the workload, waits for rollout, captures the raw workload JSON as supplementary
# evidence, and writes a structured deployment execution receipt.
rollout_workload() {
  local ns="$1" kind="$2" name="$3"
  local snapshot="${RECEIPTS_DIR}/${ns}-${name}.json"
  echo "=== rollout ${ns}/${kind}/${name}"
  kubectl rollout restart "${kind}/${name}" -n "${ns}"
  if ! kubectl rollout status "${kind}/${name}" -n "${ns}" --timeout=600s; then
    kubectl get "${kind}/${name}" -n "${ns}" -o yaml > "${RECEIPTS_DIR}/${name}-FAILED.yaml" || true
    if kubectl get "${kind}/${name}" -n "${ns}" -o json > "${snapshot}" 2>/dev/null; then
      write_deployment_execution_receipt "${ns}" "${kind}" "${name}" "${snapshot}" "ROLLOUT_FAILED" || true
    fi
    return 1
  fi
  kubectl get "${kind}/${name}" -n "${ns}" -o json > "${snapshot}"
  write_deployment_execution_receipt "${ns}" "${kind}" "${name}" "${snapshot}" "ROLLOUT_COMPLETE"
}

# pod_image_ids <namespace> <kind> <name> -> prints container imageID digests
pod_image_ids() {
  local ns="$1" kind="$2" name="$3"
  local selector
  selector="$(kubectl get "${kind}/${name}" -n "${ns}" -o jsonpath='{.spec.selector.matchLabels}' 2>/dev/null || true)"
  if [[ -z "${selector}" || "${selector}" == "null" ]]; then
    kubectl get "${kind}/${name}" -n "${ns}" -o jsonpath='{.spec.selector}' | tr -d '{}"' | tr ',' '\n' | sed 's/^ *//;s/ *$//' | grep -v '^$' || true
    return 0
  fi
  # convert {"a":"b"} jsonpath map into -l selector
  local ls
  ls="$(echo "${selector}" | python3 -c 'import sys,json; print(",".join(f"{k}={v}" for k,v in json.load(sys.stdin).items()))' 2>/dev/null || true)"
  [[ -n "${ls}" ]] && kubectl get pods -n "${ns}" -l "${ls}" -o jsonpath='{range .items[*]}{.status.containerStatuses[*].imageID}{"\n"}{end}'
}

# health_check <url> <name> -> appends result to $HEALTH_RESULTS (name|url|code|ms)
# Retries with backoff: a rollout-restarted site's ingress endpoint can take
# tens of seconds to start serving 200 (pod warmup + endpoint propagation).
# A single-shot probe right after rollout completion flakes the pipeline on
# an otherwise healthy site (run 133: NCD rollout ROLLOUT_COMPLETE, then the
# one-shot curl timed out at 000/20s and failed the deploy stage).
# Only the final outcome is appended to HEALTH_RESULTS so receipt parsing
# sees one entry per site.
HEALTH_RESULTS="${HEALTH_RESULTS:-}"
HEALTH_CHECK_ATTEMPTS="${HEALTH_CHECK_ATTEMPTS:-6}"
HEALTH_CHECK_DELAY="${HEALTH_CHECK_DELAY:-10}"
health_check() {
  local url="$1" name="$2"
  local out code time_total i
  code="000"
  time_total="0"
  for ((i = 1; i <= HEALTH_CHECK_ATTEMPTS; i++)); do
    out="$(curl -sk -o /dev/null -w "%{http_code} %{time_total}" --max-time 20 "${url}/health" || echo "000 0")"
    code="$(echo "${out}" | awk '{print $1}')"
    time_total="$(echo "${out}" | awk '{print $2}')"
    echo "health ${name}: ${code} (${time_total}s) [attempt ${i}/${HEALTH_CHECK_ATTEMPTS}]"
    if [[ "${code}" == "200" ]]; then
      HEALTH_RESULTS="${HEALTH_RESULTS}${name}|${url}/health|${code}|${time_total}"$'\n'
      return 0
    fi
    if [[ "${i}" -lt "${HEALTH_CHECK_ATTEMPTS}" ]]; then
      sleep "${HEALTH_CHECK_DELAY}"
    fi
  done
  HEALTH_RESULTS="${HEALTH_RESULTS}${name}|${url}/health|${code}|${time_total}"$'\n'
  return 1
}

site_verdict() {
  # site_verdict <site> <checks-passed-count> <checks-total>
  local site="$1" pass="$2" total="$3"
  if [[ "${pass}" -eq "${total}" && "${total}" -gt 0 ]]; then echo "PASS"; else echo "FAIL"; fi
}
