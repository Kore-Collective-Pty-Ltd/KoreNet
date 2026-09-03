#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="${SCRIPT_DIR}/mcp-vectormesh-deployment.yaml"

: "${VECTORMESH_WORKLOAD_IDENTITY_CLIENT_ID:?required}"
: "${VECTORMESH_PGHOST:?required}"
: "${VECTORMESH_PGDATABASE:?required}"
: "${VECTORMESH_PGUSER:?required}"
if ! [[ "${VECTORMESH_WORKLOAD_IDENTITY_CLIENT_ID}" =~ ^[0-9a-fA-F-]{36}$ ]]; then
  echo "FATAL: VECTORMESH_WORKLOAD_IDENTITY_CLIENT_ID is not a GUID" >&2
  exit 1
fi
if ! [[ "${VECTORMESH_IMAGE_DIGEST:-}" =~ ^[a-f0-9]{64}$ ]]; then
  echo "FATAL: VECTORMESH_IMAGE_DIGEST must be a lowercase SHA-256 digest" >&2
  exit 1
fi
if ! command -v envsubst >/dev/null 2>&1; then
  echo "FATAL: envsubst is required" >&2
  exit 1
fi

export VECTORMESH_WORKLOAD_IDENTITY_CLIENT_ID VECTORMESH_IMAGE_DIGEST
export VECTORMESH_PGHOST VECTORMESH_PGDATABASE VECTORMESH_PGUSER
VARS='${VECTORMESH_WORKLOAD_IDENTITY_CLIENT_ID} ${VECTORMESH_IMAGE_DIGEST} ${VECTORMESH_PGHOST} ${VECTORMESH_PGDATABASE} ${VECTORMESH_PGUSER}'
envsubst "${VARS}" < "${MANIFEST}" | kubectl apply --dry-run=server -f -
envsubst "${VARS}" < "${MANIFEST}" | kubectl apply -f -
kubectl rollout status deployment/mcp-vectormesh -n default --timeout=600s