#!/usr/bin/env bash
set -euo pipefail

VALUES_FILE="${1:-./config/values.yaml}"
RETRIES="${RETRIES:-5}"
BACKOFF_SECS="${BACKOFF_SECS:-10}"
SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-}"

notify() {
  local msg="$1"
  if [[ -n "${SLACK_WEBHOOK_URL}" ]]; then
    curl -sS -X POST -H 'Content-type: application/json' --data "{\"text\":\"${msg}\"}" "${SLACK_WEBHOOK_URL}" >/dev/null || true
  fi
  echo "${msg}"
}

check_ctx() {
  kubectl cluster-info >/dev/null 2>&1 || { echo "kubectl not connected"; exit 1; }
  kubectl config current-context | grep -qi "akskoreneet" || echo "WARN: Not on akskoreneet context"
}

apply_with_retry() {
  local file="$1"
  local attempt=1
  until kubectl apply -f "$file"; do
    if (( attempt >= RETRIES )); then
      notify "Deployment failed after ${RETRIES} attempts for ${file}"
      return 1
    fi
    notify "Apply failed for ${file}, retrying ${attempt}/${RETRIES} after ${BACKOFF_SECS}s..."
    sleep "${BACKOFF_SECS}"
    attempt=$((attempt+1))
  done
}

main() {
  check_ctx
  notify "Starting KoreNet deployment using ${VALUES_FILE}"

  notify "Applying base Fabric components"
  apply_with_retry "${VALUES_FILE}"

  notify "Core modules applied. Verifying deployments across all namespaces..."
  kubectl get deployments --all-namespaces

  notify "KoreNet deployment completed."
}

main "$@"
