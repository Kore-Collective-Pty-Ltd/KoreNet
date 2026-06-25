# MCP Auditor — Deployment Guide

## Overview

The `mcp-auditor` is a **read-only** MCP server for audit observability. It uses
**Azure AD Workload Identity** for authentication — no static JWT or secret is
stored anywhere.

### Access Level: READ-ONLY

| Capability | Granted | Notes |
|---|---|---|
| Service Bus Receive (peek) | Yes | Peek audit events only |
| Service Bus Send/Publish | **NO** | Cannot emit events |
| Key Vault Secrets | **NO** | No access to signing keys or secrets |
| Runbook Execute | **NO** | Cannot trigger any state change |
| Payment/Settlement Mutation | **NO** | Zero write access to financial state |
| KoreNet API Read | Yes | Read-only audit/evidence/recon endpoints |

## Prerequisites

1. AKS cluster `akskoreneet` with OIDC issuer enabled
2. `mcp-infra.bicep` deployed (creates the `uami-mcp-auditor` managed identity)
3. Container image built and pushed to `korenetsacr.azurecr.io/korenet/mcp-auditor:1.0.0`

## Deployment Steps

### Step 1: Deploy the Bicep identity module (if not already deployed)

```bash
# Deploy mcp-infra (creates uami-mcp-auditor with SB Data Receiver ONLY)
az deployment group create \
  -g korenetprod \
  -f infra/bicep/mcp-infra.bicep \
  -p environment=prod \
  -p existingAksResourceGroup=korenetprod

# Note the mcpAuditorClientId output — you need it for Step 3
```

### Step 2: Create the federated credential (Workload Identity binding)

```bash
OIDC_ISSUER=$(az aks show -n akskoreneet -g korenetprod \
  --query "oidcIssuerProfile.issuerUrl" -o tsv)

az deployment group create \
  -g korenetprod \
  -f infra/bicep/auditor-identity-federation.bicep \
  -p aksOidcIssuerUrl="$OIDC_ISSUER" \
  -p prefix="korenet-prod"
```

### Step 3: Deploy the Helm chart

```bash
# Get the client ID from Step 1 output
AUDITOR_CLIENT_ID=$(az identity show \
  -n uami-mcp-auditor-korenet-prod \
  -g korenetprod \
  --query clientId -o tsv)

helm upgrade --install mcp-auditor infra/helm/mcp-auditor \
  --namespace korenet \
  --set azure.clientId="$AUDITOR_CLIENT_ID" \
  --set azure.tenantId="c44685be-fd01-4433-a3b6-c46d3e11b82c" \
  --set serviceAccount.annotations."azure\.workload\.identity/client-id"="$AUDITOR_CLIENT_ID"
```

### Step 4: Verify

```bash
# Check pod is running
kubectl get pods -n korenet -l app.kubernetes.io/name=mcp-auditor

# Health check
kubectl port-forward -n korenet svc/mcp-auditor-mcp-auditor 9114:9114
curl http://localhost:9114/health
```

Expected health response:
```json
{
  "status": "healthy",
  "server": "auditor-mcp",
  "version": "1.0.0",
  "accessLevel": "READ_ONLY",
  "capabilities": [
    "auditor.getAuditTrail",
    "auditor.getSettlementEvidence",
    "auditor.getReconciliationState",
    "auditor.getExceptionQueue",
    "auditor.getSlaCompliance",
    "auditor.getRunbookHistory",
    "auditor.getPnrStatus"
  ]
}
```

## Security Guarantees

- **No static secrets**: Authentication is via Azure AD Workload Identity.
  The managed identity (`uami-mcp-auditor`) has a federated credential bound
  to the `mcp-auditor-sa` ServiceAccount. Azure AD issues short-lived tokens
  at runtime — nothing is stored in Key Vault or environment variables.

- **Least-privilege RBAC**: The identity has ONLY `Service Bus Data Receiver`
  on `korenet-servicebus`. It cannot publish events, read Key Vault secrets,
  or call any write/execute endpoint.

- **Read-only tools**: The MCP server exposes only `auditor.*` read tools.
  There are no `runbooks.execute`, `eventbus.publish`, or mutation endpoints.

## Revoking Access

To revoke the auditor identity:

```bash
# Delete the federated credential (breaks Workload Identity binding)
az identity federated-credential delete \
  -n aks-korenet-mcp-auditor-sa \
  --identity-name uami-mcp-auditor-korenet-prod \
  -g korenetprod

# Or delete the managed identity entirely
az identity delete -n uami-mcp-auditor-korenet-prod -g korenetprod
```
