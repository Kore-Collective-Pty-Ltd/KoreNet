---
name: testing-korenet-api
description: Test KoreNet API auth flows, production cards/CRM login entrypoints, FastAPI endpoints, and Teams/Copilot agent manifest health.
---
# KoreNet API Testing

## Overview
Test the KoreNet FastAPI application locally using Docker or direct uvicorn. For live cards/API/CRM auth regressions, validate the production C# API and CRM portal endpoints directly with redacted evidence. For Teams/Copilot agent manifest changes, test the manifest tree and generated ZIPs directly when tenant/runtime credentials are unavailable.

## Devin Secrets Needed
- `KORENET_ADMIN_PASSWORD` — Admin password for API authentication
- `KORENET_JWT_SECRET` — JWT signing secret for token generation
- `GITHUB_TOKEN` or `GH_TOKEN` — Needed only when verifying live GitHub repository posture endpoints
- `KUBECONFIG` or AKS workload identity environment — Needed only when verifying live cluster/runtime posture
- Azure CLI access / AKS admin kubeconfig — Needed when inspecting live `akskoreneet` deployments or Kubernetes secrets
- CRM Azure app credentials / Key Vault access — Needed only when validating CRM M365 client-secret wiring
- `KORENET_EVENTHUB_CONNECTION_STRING` — Needed only when verifying live EventHub publishing/fallback behavior

## Prerequisites
- Docker installed and running
- Repository cloned at `/home/ubuntu/repos/KoreNet`

## Running Tests (Unit)
```bash
cd ~/repos/KoreNet && source .venv/bin/activate && python -m pytest -q
```
Expect 759+ tests passing.

## Building & Running Docker Container
```bash
cd /home/ubuntu/repos/KoreNet
docker build -t korenet-api:latest -f deploy/korenet-api/Dockerfile .
docker run -d --name korenet-api -p 8000:8000 \
  -e KORENET_JWT_SECRET=$KORENET_JWT_SECRET \
  -e KORENET_ADMIN_PASSWORD=$KORENET_ADMIN_PASSWORD \
  korenet-api:latest
```

## Running Without Docker
```bash
cd ~/repos/KoreNet && source .venv/bin/activate
KORENET_JWT_SECRET=$KORENET_JWT_SECRET KORENET_ADMIN_PASSWORD=$KORENET_ADMIN_PASSWORD \
  python -m uvicorn korenet_infrastructure.api.app:app --host 0.0.0.0 --port 8000
```

## Authentication
- **Admin credentials**: username=`admin`, password from `KORENET_ADMIN_PASSWORD` secret
- **Get token**: `POST /api/v1/auth/login` with JSON `{"username":"admin","password":"<KORENET_ADMIN_PASSWORD>"}`
- **Use token**: `Authorization: Bearer <token>` header on all protected endpoints

## Production Cards/API/CRM Auth Smoke Testing
Use this for live `cards.korenet.cloud`, `api.korenet.cloud`, and `crm.korenet.cloud` auth regressions.

General rules:
- Do not print secret or token values. Report HTTP statuses, booleans, and token/session token lengths only.
- Prefer browser evidence for visible entrypoints and shell evidence for API/AAD token assertions.
- If testing a CRM M365 repair, a successful redirect to Microsoft plus Azure AD client-credentials token issuance proves the client secret is accepted; completing the callback still requires a real Microsoft user session.

Suggested live checks:
1. `GET https://cards.korenet.cloud/login` returns 200 and renders without visible secret/config errors.
2. `GET https://cards.korenet.cloud/health`, `GET https://api.korenet.cloud/health`, and `GET https://crm.korenet.cloud/health` return 200.
3. `POST https://api.korenet.cloud/api/auth/login` with an intentionally wrong superadmin password returns 401, `success:false`, and no token fields.
4. Retrieve `KORENET_ADMIN_PASSWORD` from the live AKS secret in memory only, then validate superadmin login returns 200 with non-empty token and session token lengths.
5. Inspect the active public API path: ingress/service selector should target `app=korenet-api`, and the active pod should have `SuperAdmin__Password`, `SuperAdmin__Email`, and `KORENET_ADMIN_PASSWORD` present.
6. For CRM M365 secret issues, compare Kubernetes `AZURE_CLIENT_SECRET` to Key Vault `AZURE-CLIENT-SECRET` in memory only, then request an Azure AD client-credentials token for Graph `.default`; `AADSTS7000215` or `invalid_client` means the repair did not work.
7. `GET https://crm.korenet.cloud/auth/login` should render the KoreNet sign-in page.
8. `GET https://crm.korenet.cloud/auth/login/m365` or clicking the Microsoft 365 button should redirect to `login.microsoftonline.com`, not fail locally with `M365 not configured` or `AADSTS7000215`.

## Key Endpoints to Test
| Endpoint | Method | Auth | Description |
|---|---|---|---|
| `/api/v1/health` | GET | No | Health check, expect `OPERATIONAL` |
| `/api/v1/auth/login` | POST | No | Get JWT token |
| `/api/v1/fleet/manifests/health` | GET | No | Agent manifest readiness registry |
| `/api/v1/github/repository-access` | GET | GitHub token for live check | Repository posture |
| `/api/v1/cluster/runtime-access` | GET | Kube config/workload identity for live check | Cluster posture |
| `/api/v1/entra/agents365-access` | GET | Azure app credentials for live check | Entra/Agents 365 posture |
| `/api/v1/certification/start-all-sa` | POST | Yes (`system:config`) | Start all 8 SA certifications |
| `/api/v1/certification/list` | GET | Yes | List all certifications |
| `/api/v1/certification/{cert_id}/fast-track` | POST | Yes (`system:config`) | Fast-track a certification |
| `/api/v1/certification/dashboard` | GET | Yes | Certification dashboard |
| `/api/v1/certification/compliance/summary` | GET | Yes | Compliance summary |
| `/api/v1/payments` | POST | Yes | Process payment |

## Agent Manifest Package Health Testing
Use this for Teams/Copilot manifest changes under `MSTeamsNotification.Module/TeamsAgentManifests`.

Core health criteria:
- Exactly 23 agent folders with `manifest.json`.
- Every agent ZIP/source folder has `manifest.json`, `declarative-agent-manifest.json`, `korenet-tools-plugin.json`, `korenet-tools-openapi.json`, `color.png`, `outline.png`, and `README.md`.
- Teams manifest version is `1.19`; declarative agent version is `v1.6`; plugin schema is `v2.2`.
- Each manifest has non-empty `bots` and `copilotAgents.declarativeAgents`.
- Each declarative agent has `korenetTraining.state == "manifest-complete"` when training readiness is being verified.
- Instructions include the required posture/training markers for two-way communication, EventHub, Graph API, GitHub, cluster/runtime, and Entra/Agents 365.
- Plugin `functions` and OpenAPI `operationId`s include the expected tool contract set before considering an agent healthy.
- For generated packages, verify the expected number of `*-<version>.zip` files and parse every packaged JSON file.

When PowerShell is unavailable, do not claim `Build-AgentManifests.ps1` itself ran. Instead, either install/use `pwsh` or run a read-only Python verifier over the existing manifest tree and ZIPs and report that limitation clearly.

## Testing Checklist
1. Health endpoint returns 200 without auth
2. Protected endpoints return 401 without token
3. Admin login returns valid JWT token
4. For live cards/API/CRM auth fixes, run the production smoke checks above and collect redacted shell plus browser evidence
5. Agent manifest health returns expected agent count and all healthy when testing manifest changes
6. Start all SA certifications creates 8 certs (SARB, PASA, SAMOS, PayShap, EFT, FSCA, FIC, AML)
7. Fast-track sets status=ACTIVE and checklist_completed==checklist_total
8. Dashboard checklist_progress matches compliance summary rates (no contradictions)

## Permission System
- Valid permissions are defined in the `Permission` enum
- Admin-level operations use `system:config`
- Compliance read operations use `compliance:read`
- Do NOT use `admin:manage`, `webhook:manage`, `tenant:manage`, or `compliance:review` — these don't exist in the enum and will always 403

## AKS Deployment (Production)
- ACR: `korenetsacr.azurecr.io`
- AKS cluster: `akskoreneet`
- Host: `api.korenet.cloud`
- Requires Azure CLI (`az`) and `kubectl`
- Public C# API host: `api.korenet.cloud`
- Cards portal host: `cards.korenet.cloud`
- CRM portal host: `crm.korenet.cloud`
- See `.agents/skills/aks-deployment/SKILL.md` for full AKS deployment steps

## Common Issues
- If Docker build fails, ensure `requirements.txt` exists at repo root
- The API uses in-memory storage by default — data is lost on restart
- PostgreSQL connection via `KORENET_PG_CONNECTION_STRING` env var (from Azure Key Vault in production)
- SQLite fallback (`korenet.db`) may appear in repo root — do not commit it
- `AADSTS7000215` from CRM M365 auth usually means the deployed `AZURE_CLIENT_SECRET` is stale or not the secret value; validate Key Vault and Kubernetes secret values without printing them.
