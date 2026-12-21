#!/usr/bin/env bash
# Run finalize_m1_settlement_and_broadcast.py with secrets pulled straight
# from the korenet-secrets k8s secret — values are never printed or written
# to disk. Requires: kubectl context pointing at the korenet cluster.
set -euo pipefail

NS="${KORENET_NAMESPACE:-korenet}"
SECRET="${KORENET_SECRET:-korenet-secrets}"

echo ">> Pulling JWT_SECRET (jwt-secret-key) and LICK_HMAC_KEY (KORE_LICK_HMAC_KEY) from ${SECRET}/${NS} ..."

export JWT_SECRET
JWT_SECRET=$(kubectl get secret "$SECRET" -n "$NS" -o jsonpath='{.data.jwt-secret-key}' | base64 -d)

export LICK_HMAC_KEY
LICK_HMAC_KEY=$(kubectl get secret "$SECRET" -n "$NS" -o jsonpath='{.data.KORE_LICK_HMAC_KEY}' | base64 -d)

# Azure SQL auth: try env token first, else Azure CLI, else AKS workload identity
# (handled inside the script). Optional overrides:
#   KORENET_SQL_ACCESS_TOKEN  - pre-fetched Entra token for the SQL server
#   KORENET_API_URL           - defaults to https://api.korenet.cloud/api

cd "$(dirname "$0")"
exec python finalize_m1_settlement_and_broadcast.py "$@"
