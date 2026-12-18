#!/usr/bin/env bash
# Merge keys into korenet-secrets without removing existing keys.
#
# Usage:
#   merge-korenet-secret.sh <namespace> [--replicate-from NS] [--from-file KEY=PATH ...] [KEY=VALUE ...]
#
# Existing secret data is exported first; supplied keys overwrite or add entries.
# Keys not mentioned in this invocation are preserved.
set -euo pipefail

SECRET_NAME="${KORENET_SECRET_NAME:-korenet-secrets}"

usage() {
  echo "Usage: $0 <namespace> [--replicate-from NS] [--from-file KEY=PATH ...] [KEY=VALUE ...]" >&2
  exit 1
}

[ $# -ge 1 ] || usage

NAMESPACE="$1"
shift

REPLICATE_FROM=""
WORK_DIR="$(mktemp -d)"
TMP_DIR="${WORK_DIR}/merged"
OVERRIDE_DIR="${WORK_DIR}/overrides"
cleanup() { rm -rf "${WORK_DIR}"; }
trap cleanup EXIT
mkdir -p "${TMP_DIR}" "${OVERRIDE_DIR}"

export_existing_secret() {
  local ns="$1"
  kubectl get secret "${SECRET_NAME}" -n "${ns}" -o json | python3 -c "
import base64
import json
import os
import sys

out_dir = sys.argv[1]
payload = json.load(sys.stdin)
for key, value in (payload.get('data') or {}).items():
    path = os.path.join(out_dir, key)
    with open(path, 'wb') as handle:
        handle.write(base64.b64decode(value))
" "${TMP_DIR}"
}

FROM_FILE_MODE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --replicate-from)
      REPLICATE_FROM="${2:-}"
      shift 2
      ;;
    --from-file)
      FROM_FILE_MODE=1
      shift
      ;;
    *)
      if [ "${FROM_FILE_MODE}" -eq 1 ]; then
        FROM_FILE_MODE=0
        key="${1%%=*}"
        path="${1#*=}"
        if [ -z "${key}" ] || [ "${key}" = "$1" ] || [ ! -f "${path}" ]; then
          echo "Invalid --from-file argument: $1" >&2
          exit 1
        fi
        cp "${path}" "${OVERRIDE_DIR}/${key}"
      else
        key="${1%%=*}"
        value="${1#*=}"
        if [ -z "${key}" ] || [ "${key}" = "$1" ]; then
          echo "Invalid KEY=VALUE argument: $1" >&2
          exit 1
        fi
        printf '%s' "${value}" > "${OVERRIDE_DIR}/${key}"
      fi
      shift
      ;;
  esac
done

if [ -n "${REPLICATE_FROM}" ] && kubectl get secret "${SECRET_NAME}" -n "${REPLICATE_FROM}" >/dev/null 2>&1; then
  export_existing_secret "${REPLICATE_FROM}"
elif kubectl get secret "${SECRET_NAME}" -n "${NAMESPACE}" >/dev/null 2>&1; then
  export_existing_secret "${NAMESPACE}"
fi

cp -R "${OVERRIDE_DIR}/." "${TMP_DIR}/"

if [ -z "$(find "${TMP_DIR}" -mindepth 1 -print -quit 2>/dev/null)" ]; then
  echo "No secret keys to merge for ${NAMESPACE}/${SECRET_NAME}" >&2
  exit 1
fi

kubectl create secret generic "${SECRET_NAME}" \
  --from-file="${TMP_DIR}" \
  -n "${NAMESPACE}" \
  --dry-run=client -o yaml | kubectl apply -f -
