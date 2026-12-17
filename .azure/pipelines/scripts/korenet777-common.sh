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

# rollout_workload <namespace> <kind:deploy|sts> <name>
# Restarts the workload, waits for rollout, captures a JSON receipt.
rollout_workload() {
  local ns="$1" kind="$2" name="$3"
  echo "=== rollout ${ns}/${kind}/${name}"
  kubectl rollout restart "${kind}/${name}" -n "${ns}"
  if ! kubectl rollout status "${kind}/${name}" -n "${ns}" --timeout=600s; then
    kubectl get "${kind}/${name}" -n "${ns}" -o yaml > "${RECEIPTS_DIR}/${name}-FAILED.yaml" || true
    return 1
  fi
  kubectl get "${kind}/${name}" -n "${ns}" -o json > "${RECEIPTS_DIR}/${ns}-${name}.json"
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
HEALTH_RESULTS="${HEALTH_RESULTS:-}"
health_check() {
  local url="$1" name="$2"
  local out code time_total
  out="$(curl -sk -o /dev/null -w "%{http_code} %{time_total}" --max-time 20 "${url}/health" || echo "000 0")"
  code="$(echo "${out}" | awk '{print $1}')"
  time_total="$(echo "${out}" | awk '{print $2}')"
  HEALTH_RESULTS="${HEALTH_RESULTS}${name}|${url}/health|${code}|${time_total}"$'\n'
  echo "health ${name}: ${code} (${time_total}s)"
  [[ "${code}" == "200" ]]
}

site_verdict() {
  # site_verdict <site> <checks-passed-count> <checks-total>
  local site="$1" pass="$2" total="$3"
  if [[ "${pass}" -eq "${total}" && "${total}" -gt 0 ]]; then echo "PASS"; else echo "FAIL"; fi
}
