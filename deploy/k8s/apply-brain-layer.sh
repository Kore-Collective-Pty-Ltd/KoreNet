#!/usr/bin/env bash
# apply-brain-layer.sh — fail-closed applier for the Sovereign Intelligence
# Brain Layer Kubernetes manifests.
#
# Substitutes the deployment-specific values into deploy/k8s/mcp-brain-layer.yaml
# via envsubst and pipes the result to `kubectl apply`. It REFUSES to run if the
# Workload-Identity client-id is not supplied (fail-closed — never applies a
# ServiceAccount with an empty/placeholder identity).
#
# Required:
#   MCP_BRAIN_CLIENT_ID   UAMI clientId (Bicep output brainClientId)
#
# Optional (documented defaults applied if unset):
#   MCP_BRAIN_TENANT_ID          (default: KoreNet tenant)
#   MCP_BRAIN_PGHOST             (default: korenetprog.postgres.database.azure.com)
#   MCP_BRAIN_PGDATABASE         (default: korenet_brain)
#   MCP_BRAIN_PGUSER             (default: mcp_brain)
#   MCP_BRAIN_SERVICE_BUS_FQDN   (default: korenet-servicebus.servicebus.windows.net)
#
# Usage:
#   MCP_BRAIN_CLIENT_ID="$(az deployment group show -g korenetprod \
#     -n mcp-brain-identity --query properties.outputs.brainClientId.value -o tsv)" \
#   ./deploy/k8s/apply-brain-layer.sh                # apply
#   ./deploy/k8s/apply-brain-layer.sh --dry-run      # render + client-side dry-run
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="${SCRIPT_DIR}/mcp-brain-layer.yaml"

DRY_RUN=""
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN="--dry-run=client"
fi

# Fail-closed: a real GUID must be supplied. Reject empty or leftover placeholder.
if [[ -z "${MCP_BRAIN_CLIENT_ID:-}" || "${MCP_BRAIN_CLIENT_ID}" == "REPLACE_WITH_MCP_BRAIN_CLIENT_ID" ]]; then
  echo "FATAL: MCP_BRAIN_CLIENT_ID is not set. Provide the UAMI clientId from" >&2
  echo "       infra/bicep/mcp-brain-identity.bicep output brainClientId." >&2
  exit 1
fi
if ! [[ "${MCP_BRAIN_CLIENT_ID}" =~ ^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$ ]]; then
  echo "FATAL: MCP_BRAIN_CLIENT_ID '${MCP_BRAIN_CLIENT_ID}' is not a valid GUID." >&2
  exit 1
fi

# Documented defaults for optional values.
export MCP_BRAIN_CLIENT_ID
export MCP_BRAIN_TENANT_ID="${MCP_BRAIN_TENANT_ID:-c44685be-fd01-4433-a3b6-c46d3e11b82c}"
export MCP_BRAIN_PGHOST="${MCP_BRAIN_PGHOST:-korenetprog.postgres.database.azure.com}"
export MCP_BRAIN_PGDATABASE="${MCP_BRAIN_PGDATABASE:-korenet_brain}"
export MCP_BRAIN_PGUSER="${MCP_BRAIN_PGUSER:-mcp_brain}"
export MCP_BRAIN_SERVICE_BUS_FQDN="${MCP_BRAIN_SERVICE_BUS_FQDN:-korenet-servicebus.servicebus.windows.net}"

if ! command -v envsubst >/dev/null 2>&1; then
  echo "FATAL: envsubst not found (install gettext)." >&2
  exit 1
fi

# Restrict substitution to our own variables so nothing else in the manifest
# can be accidentally expanded.
VARS='${MCP_BRAIN_CLIENT_ID} ${MCP_BRAIN_TENANT_ID} ${MCP_BRAIN_PGHOST} ${MCP_BRAIN_PGDATABASE} ${MCP_BRAIN_PGUSER} ${MCP_BRAIN_SERVICE_BUS_FQDN}'

echo "Applying Brain Layer (client-id=${MCP_BRAIN_CLIENT_ID}, pgHost=${MCP_BRAIN_PGHOST}) ${DRY_RUN:+[dry-run]}"
envsubst "${VARS}" < "${MANIFEST}" | kubectl apply ${DRY_RUN} -f -
