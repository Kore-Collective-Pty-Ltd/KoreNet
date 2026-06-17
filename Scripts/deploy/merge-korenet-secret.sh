#!/usr/bin/env bash
# Merge keys into korenet-secrets without removing existing keys.
#
# Usage:
#   merge-korenet-secret.sh <namespace> [--from-file KEY=PATH ...] [KEY=VALUE ...]
#
# Existing secret data is exported first; supplied keys overwrite or add entries.
# Keys not mentioned in this invocation are preserved.
set -euo pipefail

SECRET_NAME="${KORENET_SECRET_NAME:-korenet-secrets}"

usage() {
  echo "Usage: $0 <namespace> [--from-file KEY=PATH ...] [KEY=VALUE ...]" >&2
  exit 1
}

[ $# -ge 1 ] || usage

NAMESPACE="$1"
shift

TMP_DIR="$(mktemp -d)"
cleanup() { rm -rf "${TMP_DIR}"; }
trap cleanup EXIT

if kubectl get secret "${SECRET_NAME}" -n "${NAMESPACE}" >/dev/null 2>&1; then
  kubectl get secret "${SECRET_NAME}" -n "${NAMESPACE}" -o json | python3 -c "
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
fi

FROM_FILE_MODE=0
while [ $# -gt 0 ]; do
  case "$1" in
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
        cp "${path}" "${TMP_DIR}/${key}"
      else
        key="${1%%=*}"
        value="${1#*=}"
        if [ -z "${key}" ] || [ "${key}" = "$1" ]; then
          echo "Invalid KEY=VALUE argument: $1" >&2
          exit 1
        fi
        printf '%s' "${value}" > "${TMP_DIR}/${key}"
      fi
      shift
      ;;
  esac
done

if [ -z "$(find "${TMP_DIR}" -mindepth 1 -print -quit 2>/dev/null)" ]; then
  echo "No secret keys to merge for ${NAMESPACE}/${SECRET_NAME}" >&2
  exit 1
fi

kubectl create secret generic "${SECRET_NAME}" \
  --from-file="${TMP_DIR}" \
  -n "${NAMESPACE}" \
  --dry-run=client -o yaml | kubectl apply -f -
