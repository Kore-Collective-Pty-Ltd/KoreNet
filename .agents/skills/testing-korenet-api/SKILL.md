---
name: testing-korenet-api
description: Test the KoreNet FastAPI application, API auth flows, and Teams/Copilot agent manifest health. Use when verifying KoreNet API endpoints, certification/payment flows, or agent manifest ZIP readiness.
---
# KoreNet API Testing

## Overview
Test the KoreNet FastAPI application locally using Docker or direct uvicorn. For Teams/Copilot agent manifest changes, test the manifest tree and generated ZIPs directly when tenant/runtime credentials are unavailable.

## Devin Secrets Needed
- `KORENET_ADMIN_PASSWORD` — Admin password for API authentication
- `KORENET_JWT_SECRET` — JWT signing secret for token generation
- `GITHUB_TOKEN` or `GH_TOKEN` — Needed only when verifying live GitHub repository posture endpoints
- `KUBECONFIG` or AKS workload identity environment — Needed only when verifying live cluster/runtime posture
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
4. Agent manifest health returns expected agent count and all healthy when testing manifest changes
5. Start all SA certifications creates 8 certs (SARB, PASA, SAMOS, PayShap, EFT, FSCA, FIC, AML)
6. Fast-track sets status=ACTIVE and checklist_completed==checklist_total
7. Dashboard checklist_progress matches compliance summary rates (no contradictions)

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
- See `.agents/skills/aks-deployment/SKILL.md` for full AKS deployment steps

## Common Issues
- If Docker build fails, ensure `requirements.txt` exists at repo root
- The API uses in-memory storage by default — data is lost on restart
- PostgreSQL connection via `KORENET_PG_CONNECTION_STRING` env var (from Azure Key Vault in production)
- SQLite fallback (`korenet.db`) may appear in repo root — do not commit it
