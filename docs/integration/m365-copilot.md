# M365 Copilot + KoreNet Integration Guide

This document describes how to connect Microsoft 365 Copilot (and Copilot Studio) to live KoreNet operational data via the MCP servers deployed on AKS.

---

## Architecture Overview

```
M365 Copilot / Copilot Studio
        │
        │ (custom connector / MCP plugin)
        ▼
  korenet-openapi.yaml  ──────────→  mcp-korenet-server (AKS, korenet-copilot ns)
  runbooks-openapi.yaml ──────────→  runbook-executor   (AKS, korenet-copilot ns)
  graph-openapi.yaml    ──────────→  mcp-graph-server   (AKS, korenet-copilot ns)
        │
        │ (all Azure SDK calls use Workload Identity)
        ▼
  Azure Service Bus + KoreNet Production API
```

---

## Option A: MCP Plugin (Recommended for Copilot Studio / GitHub Copilot)

The MCP servers expose JSON-RPC over stdio (local) or HTTP (in-cluster). For M365 Copilot Studio:

1. Deploy MCP servers to AKS (`deploy-aks.yml` workflow).
2. Expose MCP servers externally via Azure API Management or an Ingress with Entra ID auth (OAuth 2.0 / PKCE).
3. Register the MCP server URL in Copilot Studio as a **Custom Connector**.
4. Import `docs/integration/korenet-openapi.yaml` as the connector schema.

---

## Option B: Custom Connector via OpenAPI (Power Platform / Copilot Studio)

### Step-by-step

1. **Expose the MCP services** externally (APIM or Ingress + cert).
2. In **Copilot Studio** → **Connections** → **New connection** → **Import from OpenAPI**.
3. Upload `docs/integration/korenet-openapi.yaml`.
4. Set authentication to **OAuth 2.0 (Azure AD)** using the registered Entra app.
5. Test with a read-only query (`getSettlementTotals`).
6. Publish the connector and add it to your Copilot agent.

---

## Entra App Registrations Required

### 1. `app-korenet-mcp-client` (for M365 Copilot / APIM frontend)

| Setting | Value |
|---|---|
| Type | Multi-tenant or Single-tenant |
| Redirect URI | Your APIM or Copilot Studio callback URL |
| API permissions | `api://korenet-production/Settlement.Read` (delegated) |
| Auth flow | Authorization Code + PKCE |

### 2. `app-korenet-mcp-backend` (for AKS workloads — Workload Identity)

This is the managed identity (`uami-mcp-korenet`) created by Bicep. No manual app registration needed — Workload Identity handles token exchange automatically.

---

## Required API Permissions (for Graph server)

The `uami-mcp-graph` managed identity requires:

| Permission | Type | Description |
|---|---|---|
| `ChannelMessage.Send` | Application | Post messages to Teams channels |

Grant admin consent in Entra ID:
```bash
az ad app permission admin-consent --id <uami-mcp-graph-app-id>
```

---

## Federated Credential Setup (Workload Identity → Entra)

After deploying Bicep, for each managed identity, create a federated credential:

```bash
AKS_OIDC_ISSUER=$(az aks show \
  --name akskoreneet \
  --resource-group <rg> \
  --query "oidcIssuerProfile.issuerUrl" -o tsv)

# Repeat for mcp-eventbus, mcp-korenet, mcp-graph
az identity federated-credential create \
  --name korenet-copilot-mcp-korenet \
  --identity-name uami-mcp-korenet-korenet-dev \
  --resource-group <rg> \
  --issuer "$AKS_OIDC_ISSUER" \
  --subject system:serviceaccount:korenet-copilot:mcp-korenet-sa \
  --audience api://AzureADTokenExchange
```

---

## Security Notes

- All read endpoints are authenticated via Entra ID bearer tokens.
- `runbooks.execute` requires both Entra auth AND the exact confirmation phrase.
- No PII or secrets are exposed via the OpenAPI endpoints.
- Rate limiting should be applied at APIM layer for all public-facing endpoints.
- Audit logs flow to Azure Monitor + Service Bus.
