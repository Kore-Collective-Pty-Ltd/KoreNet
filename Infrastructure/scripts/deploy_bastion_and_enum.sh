#!/usr/bin/env bash
set -euo pipefail


RG="${AZ_AKS_RG:-korenetprod}"
AKS="${AZ_AKS_NAME:-akskoreneet}"
NS="${KORENET_NAMESPACE:-korenet}"
MANIFEST_REL="Infrastructure/k8s/grpc-bastion.yaml"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MANIFEST="${ROOT}/${MANIFEST_REL}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI (az) is required" >&2
  exit 1
fi
if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl is required" >&2
  exit 1
fi

if [ -z "${Azure_Service_Principal:-}" ]; then
  echo "Azure_Service_Principal env var (JSON) is required" >&2
  exit 1
fi

TMP_SP="$(mktemp)"
trap 'rm -f "$TMP_SP"' EXIT
echo "$Azure_Service_Principal" > "$TMP_SP"

CLIENT_ID="$(jq -r .clientId "$TMP_SP")"
CLIENT_SECRET="$(jq -r .clientSecret "$TMP_SP")"
TENANT_ID="$(jq -r .tenantId "$TMP_SP")"
SUBSCRIPTION_ID="$(jq -r .subscriptionId "$TMP_SP")"

echo "Azure login (SP)..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
az account set --subscription "$SUBSCRIPTION_ID"

echo "Get AKS credentials for ${AKS} in ${RG}..."
az aks get-credentials -g "$RG" -n "$AKS" --overwrite-existing

echo "Create namespace if missing: ${NS}"
kubectl get ns "$NS" >/dev/null 2>&1 || kubectl create ns "$NS"

echo "Apply grpcurl bastion pod..."
kubectl apply -n "$NS" -f "$MANIFEST"

echo "Wait for pod readiness..."
kubectl -n "$NS" wait --for=condition=Ready pod/grpc-bastion --timeout=180s

echo "Enumerate Fabric services from inside the cluster..."
echo "All services:"
kubectl -n "$NS" exec -it grpc-bastion -- grpcurl -vv -plaintext fabric-data:50051 list || true

echo "Try listing via external hostname if resolvable internally:"
kubectl -n "$NS" exec -it grpc-bastion -- sh -lc 'grpcurl -vv fabric.korenet.cloud:443 list || true'

echo "Done. You can now exec into the bastion to run further grpcurl commands:"
echo "kubectl -n ${NS} exec -it grpc-bastion -- sh"
