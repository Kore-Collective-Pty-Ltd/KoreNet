#!/usr/bin/env bash
set -euo pipefail

APP_ID="${APP_ID:-}"
APP_SECRET="${APP_SECRET:-}"
TENANT_ID="${TENANT_ID:-}"
SUBSCRIPTION_ID="${SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"

RG_AKS="${RG_AKS:-korenetprod}"
AKS_NAME="${AKS_NAME:-akskoreneet}"
NS="${NS:-korenet-prod}"

KV_SECRETS="${KV_SECRETS:-koreconfigsa}"      # SENTINEL_BEARER lives here as SENTINEL-BEARER
KV_CERTS="${KV_CERTS:-korenet-kv}"            # mTLS PFX lives here as korenet-client-mtls

PFX_NAME="${PFX_NAME:-korenet-client-mtls}"
PFX_PASS="${PFX_PASS:-B0zzwell}"
CN="${CN:-korenet-client}"
SAN="${SAN:-api.korenet.cloud,sentinel.korenet.cloud}"

DEPLOY_API="${DEPLOY_API:-korenet-v777-production-korenet-api}"

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing dependency: $1" >&2; exit 1; }; }
need az
need kubectl
need openssl
need jq

if [[ -z "${APP_ID}" || -z "${APP_SECRET}" || -z "${TENANT_ID}" ]]; then
  echo "APP_ID, APP_SECRET, TENANT_ID must be set in environment" >&2
  exit 2
fi

echo "[0] az login"
az login --service-principal -u "${APP_ID}" -p "${APP_SECRET}" --tenant "${TENANT_ID}" >/dev/null
az account set --subscription "${SUBSCRIPTION_ID}"

echo "[1] AKS creds"
az aks get-credentials -g "${RG_AKS}" -n "${AKS_NAME}" --overwrite-existing
kubectl get ns "${NS}" >/dev/null

echo "[2] Generate + publish SENTINEL_BEARER"
SENTINEL_BEARER="$(openssl rand -base64 48)"
az keyvault secret set --vault-name "${KV_SECRETS}" --name "SENTINEL-BEARER" --value "${SENTINEL_BEARER}" >/dev/null
kubectl -n "${NS}" create secret generic sentinel-secrets \
  --from-literal=SENTINEL_BEARER="${SENTINEL_BEARER}" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "[3] Generate/import mTLS client PFX + mirror to k8s TLS"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
chmod +x "${SCRIPT_DIR}/generate-mtls-client-cert.sh"
KV_CERTS="${KV_CERTS}" NS="${NS}" PFX_NAME="${PFX_NAME}" PFX_PASS="${PFX_PASS}" CN="${CN}" SAN="${SAN}" "${SCRIPT_DIR}/generate-mtls-client-cert.sh"

echo "[4] Ensure env and volume mount on API deployment"
kubectl -n "${NS}" patch deploy "${DEPLOY_API}" --type=json --patch '[{"op":"add","path":"/spec/template/spec/volumes","value":[]}]' 2>/dev/null || true
kubectl -n "${NS}" patch deploy "${DEPLOY_API}" --type=json --patch '[{"op":"add","path":"/spec/template/spec/containers/0/volumeMounts","value":[]}]' 2>/dev/null || true
kubectl -n "${NS}" patch deploy "${DEPLOY_API}" --type=json --patch '[{"op":"add","path":"/spec/template/spec/containers/0/env","value":[]}]' 2>/dev/null || true

PATCHES="[]"
HAS_VOL=$(kubectl -n "${NS}" get deploy "${DEPLOY_API}" -o json | jq '[.spec.template.spec.volumes // [] | .[] | select(.name=="korenet-client-mtls")] | length')
HAS_MNT=$(kubectl -n "${NS}" get deploy "${DEPLOY_API}" -o json | jq '[.spec.template.spec.containers[0].volumeMounts // [] | .[] | select(.name=="korenet-client-mtls" and .mountPath=="/etc/korenet/client-mtls")] | length')
HAS_ENV=$(kubectl -n "${NS}" get deploy "${DEPLOY_API}" -o json | jq '[.spec.template.spec.containers[0].env // [] | .[] | select(.name=="SENTINEL_BEARER")] | length')

if [[ "${HAS_VOL}" -eq 0 ]]; then
  PATCHES=$(echo "${PATCHES}" | jq '. + [{"op":"add","path":"/spec/template/spec/volumes/-","value":{"name":"korenet-client-mtls","secret":{"secretName":"korenet-client-mtls"}}}]')
fi
if [[ "${HAS_MNT}" -eq 0 ]]; then
  PATCHES=$(echo "${PATCHES}" | jq '. + [{"op":"add","path":"/spec/template/spec/containers/0/volumeMounts/-","value":{"name":"korenet-client-mtls","mountPath":"/etc/korenet/client-mtls","readOnly":true}}]')
fi
if [[ "${HAS_ENV}" -eq 0 ]]; then
  PATCHES=$(echo "${PATCHES}" | jq '. + [{"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"SENTINEL_BEARER","valueFrom":{"secretKeyRef":{"name":"sentinel-secrets","key":"SENTINEL_BEARER"}}}}]')
fi

if [[ "$(echo "${PATCHES}" | jq 'length')" -gt 0 ]]; then
  kubectl -n "${NS}" patch deploy "${DEPLOY_API}" --type=json --patch "$(echo "${PATCHES}")"
fi

echo "[5] Rollout restart and wait"
kubectl -n "${NS}" rollout restart deploy "${DEPLOY_API}"
kubectl -n "${NS}" rollout status deploy "${DEPLOY_API}" --timeout=300s || true

echo "[6] Verification snapshot"
kubectl -n "${NS}" get deploy "${DEPLOY_API}" -o wide
kubectl -n "${NS}" get po -l app.kubernetes.io/name=korenet-api -o wide || true
kubectl -n "${NS}" get endpoints -l app.kubernetes.io/name=korenet-api -o wide || true

echo "[7] In-cluster smoke: API heads + fabric ALPN h2"
set +e
kubectl -n "${NS}" run smoke-verify --image=curlimages/curl:8.9.1 -it --rm --restart=Never -- sh -c '
set -e
echo "DNS:"
nslookup api.korenet.cloud || true
nslookup fabric.korenet.cloud || true
echo "API HEAD:"
for p in /api/v1/workflows/kip-resync /api/v1/workflows/release /api/v1/workflows/global-release /api/v1/postpaymentreport; do
  echo "== $p"
  curl -sS -m 15 -I https://api.korenet.cloud"$p" || true
done
echo "ALPN h2 fabric:"
apk add --no-cache openssl >/dev/null 2>&1 || true
openssl s_client -alpn h2 -connect fabric.korenet.cloud:443 -servername fabric.korenet.cloud -brief </dev/null 2>/dev/null | head -n 20 || true
' || true
set -e

echo "[DONE]"
