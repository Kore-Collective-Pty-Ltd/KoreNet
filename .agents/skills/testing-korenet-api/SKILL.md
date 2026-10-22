---
name: testing-korenet-api
description: Test KoreNet API auth flows, production cards/CRM login entrypoints, FastAPI endpoints, Teams/Ops comms routing, and Teams/Copilot agent manifest health.
---
# KoreNet API Testing

## Overview
Test the KoreNet FastAPI application locally using Docker or direct uvicorn. For live cards/API/CRM auth regressions, validate the production C# API and CRM portal endpoints directly with redacted evidence. For Teams/Ops communication or Teams/Copilot agent manifest changes, test public routing, TLS, Graph metadata, manifest trees, and generated ZIPs directly when tenant/runtime credentials are unavailable.

## Devin Secrets Needed
- `KORENET_ADMIN_PASSWORD` — Admin password for local API authentication, provided by Devin secret management or the operator; do not retrieve it from Kubernetes secrets.
- `KORENET_JWT_SECRET` — JWT signing secret for local token generation, provided by Devin secret management or the operator.
- `GITHUB_TOKEN` or `GH_TOKEN` — Needed only when verifying live GitHub repository posture endpoints
- `KUBECONFIG` or AKS workload identity environment — Needed only for read-only live cluster/resource metadata inspection; do not read Kubernetes secret values or use `kubectl exec`.
- Azure CLI access — Needed when inspecting live `akskoreneet` deployment/resource metadata through approved OIDC/MCP paths.
- `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` — Needed only for redacted Microsoft Graph mailbox metadata checks against the configured Ops mailbox; never print token values or message subjects/bodies.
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
- Do not read, print, compare, store, or transmit live secret values from Kubernetes, Key Vault, or pods.
- Report HTTP statuses, booleans, and token/session token lengths only.
- Prefer browser evidence for visible entrypoints and shell evidence for public API responses.
- For CRM M365 repairs, a successful redirect to Microsoft proves the app is configured enough to initiate auth; completing the callback still requires a real Microsoft user session and any secret-value validation must happen through an approved secure runbook or human operator.

Suggested live checks:
1. `GET https://cards.korenet.cloud/login` returns 200 and renders without visible secret/config errors.
2. `GET https://cards.korenet.cloud/health`, `GET https://api.korenet.cloud/health`, and `GET https://crm.korenet.cloud/health` return 200.
3. `POST https://api.korenet.cloud/api/auth/login` with an intentionally wrong superadmin password returns 401, `success:false`, and no token fields.
4. If an admin password is already available through Devin secret management or a human-provided test credential, validate superadmin login returns 200 with non-empty token/session token lengths; otherwise mark the valid-login check untested instead of reading Kubernetes secrets.
5. Inspect the active public API routing with read-only resource metadata only: ingress/service selector should target `app=korenet-api`, and deployment env/secretKeyRef names should declare `SuperAdmin__Password`, `SuperAdmin__Email`, and `KORENET_ADMIN_PASSWORD` without reading values or executing into pods.
6. For CRM M365 secret issues, do not read or compare secret values. Verify metadata such as configured key names, recent rotation timestamps, rollout status, and downstream symptoms; if raw secret validation is required, delegate it to an approved secure runbook or human operator.
7. `GET https://crm.korenet.cloud/auth/login` should render the KoreNet sign-in page.
8. `GET https://crm.korenet.cloud/auth/login/m365` or clicking the Microsoft 365 button should redirect to `login.microsoftonline.com`, not fail locally with `M365 not configured` or `AADSTS7000215`.

## Production Teams/Ops Communication Smoke Testing
Use this for live Teams, Bot Framework, Ops, Fleet, and Copilot communication routing checks.

General rules:
- Treat 404 on a bare/root path as acceptable only when the specific service route under test passes and TLS is valid.
- For `teams-bot.korenet.cloud/api/messages`, an unsigned empty Bot Framework POST should reach route-level validation/auth and return `400`, `401`, or `403`. A `404`, `503`, TLS hostname mismatch, or connection error is a routing failure.
- Verify the live `korenet-comms-teams-bot` ingress backend in namespace `default`; it should route `teams-bot.korenet.cloud` to the deployed bot backend service/port, not to a service that lacks `/api/messages`.
- Confirm the TLS certificate SAN covers each host being tested. Do not bypass TLS verification for pass/fail evidence.
- For Ops mailbox checks, query Microsoft Graph metadata only (`receivedDateTime`, `isRead`, counts/status). Do not read or print subjects, bodies, tokens, or attachment contents. Do not send email as part of this skill.

Suggested live checks:
1. `kubectl get ingress korenet-comms-teams-bot -n default -o json` shows `teams-bot.korenet.cloud` with the expected TLS secret and backend service/port.
2. `kubectl get certificate teams-bot-korenet-cloud-tls -n default -o json` has `Ready=True` and `dnsNames` includes `teams-bot.korenet.cloud`.
3. `POST https://teams-bot.korenet.cloud/api/messages` with `{}` returns `400`, `401`, or `403`, not `404`/`5xx`.
4. `GET https://teams.korenet.cloud/health`, `https://msteams.korenet.cloud/health`, `https://msteams-notification.korenet.cloud/health`, `https://ops.korenet.cloud/`, and `https://koreops.korenet.cloud/` return non-5xx and no visible config errors.
5. If Azure Graph app credentials are available, verify the configured Ops mailbox from deployment/runbook context (current production default: `acbops@korenet.cloud`) returns status `200` without reading message content. Report invalid auxiliary mailboxes separately but do not fail the primary Ops path if the configured Ops mailbox passes.
6. For Fleet/Copilot, verify workload readiness and manifest health endpoints without requiring tenant interaction; mark tenant-runtime message exchange untested unless signed runtime credentials are available.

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
5. For live Teams/Ops comms fixes, verify public HTTPS, `teams-bot.korenet.cloud/api/messages`, and Graph Ops mailbox metadata without sending messages or reading message contents
6. Agent manifest health returns expected agent count and all healthy when testing manifest changes
7. Start all SA certifications creates 8 certs (SARB, PASA, SAMOS, PayShap, EFT, FSCA, FIC, AML)
8. Fast-track sets status=ACTIVE and checklist_completed==checklist_total
9. Dashboard checklist_progress matches compliance summary rates (no contradictions)

## Permission System
- Valid permissions are defined in the `Permission` enum
- Admin-level operations use `system:config`
- Compliance read operations use `compliance:read`
- Do NOT use `admin:manage`, `tenant:manage`, or `compliance:review` — these don't exist in the enum and will always 403. (`webhook:manage` IS a valid enum member — `Permission.WEBHOOK_MANAGE`.)

## AKS Deployment (Production)
- ACR: `korenetsacr.azurecr.io`
- AKS cluster: `akskoreneet`
- Requires Azure CLI (`az`) and `kubectl`
- Production hosts: `api.korenet.cloud`, `cards.korenet.cloud`, `crm.korenet.cloud`
- See `.agents/skills/aks-deployment/SKILL.md` for full AKS deployment steps

## Common Issues
- If Docker build fails, ensure `requirements.txt` exists at repo root
- The API uses in-memory storage by default — data is lost on restart
- Azure SQL connection via `KORENET_SQL_CONNECTION_STRING` env var (from Azure Key Vault in production)
- SQLite fallback (`korenet.db`) may appear in repo root — do not commit it
- `AADSTS7000215` from CRM M365 auth usually means the deployed `AZURE_CLIENT_SECRET` reference is stale, miswired, or no longer valid; agents should validate metadata, key names, rollout status, and user-visible symptoms without reading secret values.
- `teams-bot.korenet.cloud/api/messages` returning `404` means the host is probably routed to a backend without the Bot Framework message endpoint. Check ingress/service routing before changing application code.
