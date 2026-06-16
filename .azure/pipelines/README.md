# Azure DevOps Pipelines (GitHub source - no Azure Repos)

Use **Azure DevOps Pipelines** for go-live deploy and optional CI. Source code stays on
**GitHub** only - do not mirror this repo into Azure Repos or a separate DevOps git repo.

**Project:** https://dev.azure.com/KoreNet

## Source model

```
GitHub (Kore-Collective-Pty-Ltd/KoreNet)  <- single source of truth
        |
        +-- ADO Pipelines read YAML from .azure/pipelines/*.yml on GitHub
                +-- Deploy stages call Scripts/deploy/*.sh
```

When registering pipelines, choose **GitHub** as the repository type - not **Azure Repos**.

## Pipelines

| YAML | Purpose |
|------|---------|
| [go-live-full-stack-deploy.yml](./go-live-full-stack-deploy.yml) | **Primary** - API build/rollout + ingress + probes |
| [korenet-api-go-live-deploy.yml](./korenet-api-go-live-deploy.yml) | KoreNet.API only |
| [korenet-infrastructure-fastapi-deploy.yml](./korenet-infrastructure-fastapi-deploy.yml) | FastAPI build/deploy + ingress |
| [dotnet-ci.yml](./dotnet-ci.yml) | Optional .NET CI from GitHub (self-hosted `KoreNet-Private` pool) |
| [deploy-integration-config.yml](./deploy-integration-config.yml) | Fleet integration-config sync |

## One-time ADO setup

1. **Project settings -> Service connections** - confirm `AzureServiceConnection` (Contributor on `korenetprod` + ACR push).
2. **Agent pools** - confirm self-hosted `KoreNet-Private` (private AKS API access). All ADO stages—including debug CI (`dotnet-ci.yml`) and ACR build—run on this pool instead of Microsoft-hosted agents.
3. **Pipelines -> New pipeline -> GitHub** - authorize - select `Kore-Collective-Pty-Ltd/KoreNet`.
4. **Existing Azure Pipelines YAML file** - pick `.azure/pipelines/go-live-full-stack-deploy.yml`.
5. Optional: environment `production` with approval gate.

Do **not** enable "Mirror repository" or import into Azure Repos.

## Run go-live deploy

Pipeline: **Go-Live Full Stack** on branch `main`

| Parameter | Typical value |
|-----------|----------------|
| `clusterTarget` | `akskoreneet` |
| `imageTag` | empty (uses commit SHA) |
| `skipApiBuild` | `false` |
| `skipFastApiBuild` | `true` when dotnet-primary / FastAPI scaled to 0 |
| `verifyCompatRoutes` | `true` |

## Local fallback

If ADO is unavailable, run from repo root: see [Scripts/deploy/README.md](../../Scripts/deploy/README.md).

## GitHub Actions

Deploy workflows under `.github/workflows/` are **disabled** - deployment runs via ADO Pipelines
(sourced from GitHub) or local scripts. CI workflows (e.g. `dotnet-build.yml`) may still use GHA.
