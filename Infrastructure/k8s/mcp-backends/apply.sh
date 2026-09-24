#!/usr/bin/env bash
# =============================================================================
# apply.sh — MCP backend wiring + sentinel-forceclear remediation (GATED)
# -----------------------------------------------------------------------------
# READ THIS FIRST. This script does NOT run anything by itself; every mutating
# step is commented out. Uncomment a block only after the matching Key Vault
# precondition is satisfied by a human. Fail-closed by design.
#
# correlationId convention: RB-MSF-V1-mcp-wiring-<uuid>
# =============================================================================
set -euo pipefail
NS=korenet-copilot
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==[0]== READ-ONLY: current backend state"
kubectl get deploy mcp-postgres mcp-fabric-proxy mcp-foundry-toolkit -n "$NS" \
  -o "custom-columns=NAME:.metadata.name,READY:.status.readyReplicas,DESIRED:.spec.replicas"

# -----------------------------------------------------------------------------
# PRECONDITION (human, out-of-band): create/populate these in Key Vault
# `koreconfigsa` BEFORE applying anything below. Never echo secret values.
#   korenet-pg-connection-string
#   fabric-proxy-backend-config
#   foundry-toolkit-backend-config
# Verify they exist (names only; values never printed):
#   az keyvault secret list --vault-name koreconfigsa --query "[].name" -o tsv \
#     | grep -E 'korenet-pg-connection-string|fabric-proxy-backend-config|foundry-toolkit-backend-config'
# -----------------------------------------------------------------------------

echo "==[1]== Apply SecretProviderClass (no secret values; safe to apply once KV objects exist)"
# kubectl apply -f "$HERE/secretproviderclass-mcp-backends.yaml"

echo "==[2]== Patch deployments (ONE at a time; verify Ready before the next)"
# kubectl patch deploy mcp-postgres        -n "$NS" --type strategic --patch-file "$HERE/patch-mcp-postgres.yaml"
# kubectl rollout status deploy/mcp-postgres -n "$NS" --timeout=180s
#
# kubectl patch deploy mcp-fabric-proxy    -n "$NS" --type strategic --patch-file "$HERE/patch-mcp-fabric-proxy.yaml"
# kubectl rollout status deploy/mcp-fabric-proxy -n "$NS" --timeout=180s
#
# kubectl patch deploy mcp-foundry-toolkit -n "$NS" --type strategic --patch-file "$HERE/patch-mcp-foundry-toolkit.yaml"
# kubectl rollout status deploy/mcp-foundry-toolkit -n "$NS" --timeout=180s

echo "==[3]== ROLLBACK (any one):"
echo "   kubectl rollout undo deploy/<name> -n $NS"
echo "   # and if needed: kubectl delete secretproviderclass mcp-backend-secrets -n $NS"

# =============================================================================
# SEPARATE ISSUE — sentinel-forceclear-engine / -service (namespace: sentinel)
# -----------------------------------------------------------------------------
# These crash with:
#   System.ArgumentException: The connection string is missing a required
#   property: AccountEndpoint   (Microsoft.Azure.Cosmos.CosmosClient ctor)
#
# Wiring is ALREADY correct: both read `Cosmos__ConnectionString` from
# secret `korenet-secrets` (Key Vault koreconfigsa). The VALUE is empty/malformed.
# This is a Key Vault value fix only — NO manifest change required.
#
# Human fix (out-of-band; value never printed):
#   az keyvault secret set --vault-name koreconfigsa \
#     --name <Cosmos__ConnectionString-object> \
#     --value 'AccountEndpoint=https://<acct>.documents.azure.com:443/;AccountKey=<key>;'
# Then let the pods self-recover, or:
#   kubectl rollout restart deploy/sentinel-forceclear-engine  -n sentinel
#   kubectl rollout restart deploy/sentinel-forceclear-service -n sentinel
# =============================================================================
echo "Done (read-only). All mutating steps remain commented — uncomment after KV preconditions are met."
