# KoreNet MCP — Bootstrap & Operations Guide

> GitHub Copilot + M365 Copilot agent infrastructure on AKS (`akskoreneet`).
> Sovereign-grade. No hardcoded secrets. OIDC everywhere.

---

## Immutable image remediation - 2026-10-11

The MCP audit found six live deployments using mutable image tags. Their
repository definitions now pin the digests observed in Ready pods:
`mcp-bob`, `mcp-sql`, `mcp-sql-crm`, `mcp-treasury-ops`,
`mcp-workiq-sharepoint`, and `mcp-obs-coverage-intelligence`.
SQL and SQL-CRM intentionally share the same verified image repository/digest.
Only image references changed; namespaces, probes, resource limits, identities,
RBAC, ingress authentication and execution controls remain unchanged.

The observability Azure DevOps pipeline resolves both built image digests and
rejects invalid results before its existing rollout steps. This prevents the
next pipeline run from restoring a mutable MCP tag.

Validate with:

```powershell
python -m pytest tests\test_mcp_audit_image_pins.py tests\test_pin_image_digest.py tests\test_rb_mcp_bob_first_deploy_001.py tests\test_rb_mcp_fleet_digest_rollout_001.py -q
```

These are repository changes, not live execution or certification. The
historical Bob first-deploy workflow still pins its original reviewed image and
fails closed if used against the updated manifest. It is not an upgrade path;
do not broaden its allowlist to reuse it. Live convergence requires an
appropriate registered release runbook and matching signed approval.

The confirmation for `RB-MCP-GOLIVE-SCOPE-ROLLOUT-001` does not authorize these
six deployments. Immutable images and healthy probes alone do not certify
OMEGAFINAL, OMEGAFULL, OMEGAPRIME or Master Sovereign Global Audit. Authenticated
tool, tenant-isolation, release/provenance, rollback and event-delivery evidence
remain separate requirements.

## Prerequisites

- AKS cluster `akskoreneet` exists and is accessible
- Azure CLI ≥ 2.60 + Bicep CLI
- `kubectl` configured
- GitHub Actions: OIDC federation set up (see §1)
- Node.js ≥ 20 (for local MCP server dev)

---

## 1. GitHub OIDC Federation (One-Time Setup)

### Create an Entra App Registration (or use existing)

```bash
# Create app registration
az ad app create --display-name "korenet-github-deploy"

# Get the appId
APP_ID=$(az ad app list --display-name "korenet-github-deploy" --query "[0].appId" -o tsv)

# Create service principal
az ad sp create --id $APP_ID

# Add federated credential for GitHub Actions (main branch)
az ad app federated-credential create \
  --id $APP_ID \
  --parameters '{
    "name": "github-main",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:YOUR_ORG/KoreNet:ref:refs/heads/main",
    "audiences": ["api://AzureADTokenExchange"]
  }'

# Assign Contributor on resource group
az role assignment create \
  --assignee $APP_ID \
  --role Contributor \
  --scope /subscriptions/<SUBSCRIPTION_ID>/resourceGroups/<RESOURCE_GROUP>
```

### Set GitHub Repository Variables (not secrets)

Go to **Settings → Secrets and variables → Actions → Variables**:

| Variable | Value |
|---|---|
| `AZURE_CLIENT_ID` | App registration client ID |
| `AZURE_TENANT_ID` | Entra tenant ID |
| `AZURE_SUBSCRIPTION_ID` | Azure subscription ID |
| `AZURE_RESOURCE_GROUP` | Target resource group |
| `AZURE_LOCATION` | `southafricanorth` |
| `ACR_NAME` | `acrkorenet` (must be globally unique) |
| `SERVICE_BUS_NAMESPACE` | `sb-korenet-prod` |
| `MCP_EVENTBUS_CLIENT_ID` | From Bicep output (after deploy-infra) |
| `MCP_KORENET_CLIENT_ID` | From Bicep output (after deploy-infra) |
| `MCP_GRAPH_CLIENT_ID` | From Bicep output (after deploy-infra) |

**No secrets required** — all values above are non-sensitive configuration.

---

## 2. Deploy Infrastructure (Bicep)

```bash
# Trigger workflow (UI or CLI)
gh workflow run deploy-infra.yml \
  -f environment=dev \
  -f existingAksResourceGroup=rg-akskoreneet
```

Or deploy directly:

```bash
az deployment group create \
  --resource-group rg-korenet-mcp \
  --template-file infra/bicep/mcp-infra.bicep \
  --parameters infra/bicep/parameters/dev.bicepparam \
  --parameters existingAksResourceGroup=rg-akskoreneet
```

---

## 3. Set Up AKS Workload Identity

### Enable OIDC Issuer + Workload Identity on existing AKS

```bash
az aks update \
  --name akskoreneet \
  --resource-group rg-akskoreneet \
  --enable-oidc-issuer \
  --enable-workload-identity

# Get OIDC issuer URL
AKS_OIDC_ISSUER=$(az aks show \
  --name akskoreneet \
  --resource-group rg-akskoreneet \
  --query "oidcIssuerProfile.issuerUrl" -o tsv)
echo "OIDC Issuer: $AKS_OIDC_ISSUER"
```

### Create Federated Credentials (for each MCP identity)

```bash
RG=rg-korenet-mcp

for SVC in eventbus korenet graph; do
  az identity federated-credential create \
    --name korenet-copilot-mcp-${SVC} \
    --identity-name uami-mcp-${SVC}-korenet-dev \
    --resource-group $RG \
    --issuer "$AKS_OIDC_ISSUER" \
    --subject system:serviceaccount:korenet-copilot:mcp-${SVC}-sa \
    --audience api://AzureADTokenExchange
done
```

---

## 4. Update Kubernetes Service Account Annotations

Edit [deploy/k8s/serviceaccounts.yaml](deploy/k8s/serviceaccounts.yaml) and replace placeholder values:

```bash
# Get client IDs from Bicep outputs
az deployment group show \
  --resource-group rg-korenet-mcp \
  --name deploy-mcp-identities \
  --query properties.outputs
```

Set the GitHub repo variables `MCP_EVENTBUS_CLIENT_ID`, `MCP_KORENET_CLIENT_ID`, `MCP_GRAPH_CLIENT_ID`.

---

## 5. Deploy MCP Services to AKS

```bash
gh workflow run deploy-aks.yml \
  -f environment=dev \
  -f imageTag=1.0.0 \
  -f aksResourceGroup=rg-akskoreneet \
  -f enableOidcUpdate=false
```

---

## 6. Verification Steps

### Verify Service Bus publishing

```bash
# From inside cluster or via a test pod
kubectl run test-sb --image=node:20-alpine -n korenet-copilot --rm -it -- sh

# Inside the pod, use az CLI or the MCP tool
```

### Verify KoreNet API connectivity

```bash
kubectl exec -n korenet-copilot deployment/mcp-korenet -- \
  wget -qO- http://localhost:8080/readyz
```

### Verify all pods are Running

```bash
kubectl get pods -n korenet-copilot
kubectl get deployments -n korenet-copilot
```

### Verify Teams alert

Invoke the MCP tool from GitHub Copilot chat:
```
msgraph_postTeamsMessage("Test alert from MCP — correlation: test-001", correlationId: "...", severity: "LOW")
```

### Verify settlement totals (read-only)

```
korenet_getSettlementTotals(window: "2026-05-09T00:00:00Z/PT1H")
```

---

## 7. Runbook Execution (Gated)

To execute a runbook, the human operator MUST type the exact phrase:

```
CONFIRM RUNBOOK EXECUTION: RB-SETTLEMENT-RETRY-001
```

The agent will then call `runbooks_execute(...)`. Any other phrase → rejected + audit event.

---

## 8. Troubleshooting

| Symptom | Check |
|---|---|
| Pod stuck in `Pending` | `kubectl describe pod -n korenet-copilot <pod>` — check node capacity |
| `401 Unauthorized` from KoreNet API | Verify federated credential subject matches SA name exactly |
| Service Bus publish fails | Confirm `uami-mcp-eventbus` has Service Bus Data Sender role |
| Teams message fails | Confirm `ChannelMessage.Send` application permission with admin consent |
| Workload Identity token not injected | Confirm pod has label `azure.workload.identity/use: "true"` |

### Rollback

```bash
# Roll back a specific MCP deployment
kubectl rollout undo deployment/mcp-korenet -n korenet-copilot

# Roll back all
for d in mcp-eventbus mcp-korenet mcp-graph; do
  kubectl rollout undo deployment/$d -n korenet-copilot
done
```

---

## Repository Structure

```
.github/
  agents/korenet-fleet.agent.md   # KoreNet Fleet Intel agent profile
  copilot-instructions.md         # Repo-wide Copilot doctrine
  workflows/
    deploy-infra.yml              # Bicep deployment (OIDC)
    deploy-aks.yml                # AKS build+push+deploy (OIDC)
    validate.yml                  # Lint, type-check, docker build
AGENTS.md                         # Agent operating orders

infra/bicep/
  mcp-infra.bicep                 # Main entry point (no AKS creation)
  modules/
    acr.bicep
    servicebus.bicep              # 5 mandatory error topics
    identity.bicep                # 3 UAMIs + RBAC
    keyvault.bicep                # Optional
  parameters/dev.bicepparam

deploy/k8s/
  namespace.yaml
  serviceaccounts.yaml            # 3 SAs with Workload Identity
  configmaps/
    mcp-config.yaml
    mcp-graph-config.yaml
  mcp-eventbus/deployment.yaml + service.yaml
  mcp-korenet/deployment.yaml  + service.yaml
  mcp-graph/deployment.yaml    + service.yaml

tools/
  mcp-eventbus-server/            # eventbus_publish tool
  mcp-korenet-server/             # 5 read-only KoreNet tools
  mcp-graph-server/               # msgraph_postTeamsMessage tool
  runbook-executor/               # Gated state-change + audit

docs/integration/
  m365-copilot.md                 # M365 Copilot integration guide
  korenet-openapi.yaml            # Read-only KoreNet endpoints
  graph-openapi.yaml              # Teams alert minimal spec
  runbooks-openapi.yaml           # Runbook executor spec

.vscode/mcp.json                  # Local dev MCP server config
.env.example                      # Env var template (no secrets)
```
