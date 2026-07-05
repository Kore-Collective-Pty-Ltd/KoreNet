#!/usr/bin/env bash
set -euo pipefail

RESOURCE_GROUP="${AKS_RESOURCE_GROUP:-korenetprod}"
CLUSTER_NAME="${AKS_CLUSTER_NAME:-akskoreneet}"
NAMESPACE="${KORENET_API_NAMESPACE:-korenet}"
TLS_SECRET="${KORENET_API_TLS_SECRET:-korenet-api-tls}"
INGRESS_NAME="${KORENET_API_INGRESS:-korenet-api}"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found"
  exit 1
fi

if ! kubectl version --short >/dev/null 2>&1; then
  if command -v az >/dev/null 2>&1; then
    az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER_NAME}" --overwrite-existing
  fi
fi

kubectl delete certificate -n "${NAMESPACE}" "${TLS_SECRET}" >/dev/null 2>&1 || true
kubectl patch ingress -n "${NAMESPACE}" "${INGRESS_NAME}" --type='merge' -p '{"spec":{"tls":[]}}' >/dev/null 2>&1 || true

echo "Current ingress spec for ${NAMESPACE}/${INGRESS_NAME}:"
kubectl get ingress -n "${NAMESPACE}" "${INGRESS_NAME}" -o yaml || true

echo "Unbound TLS from ingress and removed certificate secret reference if present."
