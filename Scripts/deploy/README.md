# Go-live deployment

Production deploys use **Azure DevOps Pipelines** reading YAML from this **GitHub repo**.
Do not mirror code into Azure Repos ù register pipelines against GitHub directly.

See [.azure/pipelines/README.md](../../.azure/pipelines/README.md) for ADO setup.

Local scripts below are a fallback when ADO is unavailable.

## Azure DevOps (primary)

1. https://dev.azure.com/KoreNet ? **Pipelines ? New pipeline ? GitHub**
2. Select `Kore-Collective-Pty-Ltd/KoreNet` (not Azure Repos)
3. YAML: `.azure/pipelines/go-live-full-stack-deploy.yml`
4. Run on `main` with `skipFastApiBuild: true` for dotnet-primary mode

CLI trigger (after `az login`):

```bash
./Scripts/trigger-ado-go-live-full-stack.sh
```

## Local fallback

From repo root, after `az login`:

```bash
chmod +x Scripts/deploy/*.sh
./Scripts/deploy/deploy-go-live-full-stack.sh
```

## Scripts

| Script | Purpose |
|--------|---------|
| `deploy-go-live-full-stack.sh` | API rollout + ingress + probes |
| `deploy-go-live-korenet-api.sh` | API build/rollout only |
| `rollout-korenet-api.sh` | Shared rollout logic (used by ADO + local) |
| `apply-gateway-ingress.sh` | Ingress manifest apply |
| `verify-api-compat-routes.sh` | Post-deploy health probes |
| `deploy-fastapi-aks.sh` | Full FastAPI deploy (when upstream enabled) |

## GitHub Actions

Deploy workflows are **disabled** ù use ADO Pipelines or local scripts:

- `.github/workflows/go-live-korenet-api-deploy.yml`
- `.github/workflows/korenet-infrastructure-fastapi-deploy.yml`
- `.github/workflows/go-live-workflow-dispatch-relay.yml`

CI (build/test) may still run via GitHub Actions or optional ADO `dotnet-ci.yml`.
