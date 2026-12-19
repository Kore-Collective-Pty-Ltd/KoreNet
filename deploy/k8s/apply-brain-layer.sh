#!/usr/bin/env bash
# apply-brain-layer.sh — fail-closed applier for the Sovereign Intelligence
# Brain Layer Kubernetes manifests.
#
# Substitutes environment-specific values into deploy/k8s/mcp-brain-layer.yaml
# via envsubst and pipes the result to `kubectl apply`. The Workload Identity
# client ID and container image digests are pinned in the manifest.
#
# Optional (documented defaults applied if unset):
#   MCP_BRAIN_TENANT_ID          (default: KoreNet tenant)
<<<<<<< origin/main
#   MCP_BRAIN_PGHOST             (default: korenetprog.postgres.database.azure.com)
#   MCP_BRAIN_PGDATABASE         (default: korenet_brain)
#   MCP_BRAIN_PGUSER             (default: mcp_brain)
#   MCP_BRAIN_SERVICE_BUS_FQDN   (default: korenet-sbus-alias.servicebus.windows.net)
=======
#   MCP_BRAIN_SQLHOST            (default: korenet-sql-san-prod.database.windows.net)
#   MCP_BRAIN_SQLDATABASE        (default: KoreNetProd)
#   MCP_BRAIN_SQLUSER            (default: korenet-sql-admin)
#   MCP_BRAIN_SERVICE_BUS_FQDN   (default: korenet-servicebus.servicebus.windows.net)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
#
# Usage:
#   ./deploy/k8s/apply-brain-layer.sh                # apply
#   ./deploy/k8s/apply-brain-layer.sh --dry-run      # render + client-side dry-run
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="${SCRIPT_DIR}/mcp-brain-layer.yaml"

DRY_RUN=""
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN="--dry-run=client"
fi

# Documented defaults for optional values.
export MCP_BRAIN_TENANT_ID="${MCP_BRAIN_TENANT_ID:-c44685be-fd01-4433-a3b6-c46d3e11b82c}"
<<<<<<< origin/main
export MCP_BRAIN_PGHOST="${MCP_BRAIN_PGHOST:-korenetprog.postgres.database.azure.com}"
export MCP_BRAIN_PGDATABASE="${MCP_BRAIN_PGDATABASE:-korenet_brain}"
export MCP_BRAIN_PGUSER="${MCP_BRAIN_PGUSER:-mcp_brain}"
export MCP_BRAIN_SERVICE_BUS_FQDN="${MCP_BRAIN_SERVICE_BUS_FQDN:-korenet-sbus-alias.servicebus.windows.net}"
=======
export MCP_BRAIN_SERVICE_BUS_FQDN="${MCP_BRAIN_SERVICE_BUS_FQDN:-korenet-servicebus.servicebus.windows.net}"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

if ! command -v envsubst >/dev/null 2>&1; then
  echo "FATAL: envsubst not found (install gettext)." >&2
  exit 1
fi

# Restrict substitution to our own variables so nothing else in the manifest
# can be accidentally expanded.
VARS='${MCP_BRAIN_TENANT_ID} ${MCP_BRAIN_SERVICE_BUS_FQDN}'

echo "Applying Brain Layer ${DRY_RUN:+[dry-run]}"
envsubst "${VARS}" < "${MANIFEST}" | kubectl apply ${DRY_RUN} -f -
