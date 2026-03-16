# KoreNet API Testing

## Overview
Test the KoreNet FastAPI application locally using Docker or direct uvicorn.

## Devin Secrets Needed
- `KORENET_ADMIN_PASSWORD` — Admin password for API authentication
- `KORENET_JWT_SECRET` — JWT signing secret for token generation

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
| `/api/v1/certification/start-all-sa` | POST | Yes (`system:config`) | Start all 8 SA certifications |
| `/api/v1/certification/list` | GET | Yes | List all certifications |
| `/api/v1/certification/{cert_id}/fast-track` | POST | Yes (`system:config`) | Fast-track a certification |
| `/api/v1/certification/dashboard` | GET | Yes | Certification dashboard |
| `/api/v1/certification/compliance/summary` | GET | Yes | Compliance summary |
| `/api/v1/payments` | POST | Yes | Process payment |

## Testing Checklist
1. Health endpoint returns 200 without auth
2. Protected endpoints return 401 without token
3. Admin login returns valid JWT token
4. Start all SA certifications creates 8 certs (SARB, PASA, SAMOS, PayShap, EFT, FSCA, FIC, AML)
5. Fast-track sets status=ACTIVE and checklist_completed==checklist_total
6. Dashboard checklist_progress matches compliance summary rates (no contradictions)

## Permission System
- Valid permissions are defined in the `Permission` enum
- Admin-level operations use `system:config`
- Compliance read operations use `compliance:read`
- Do NOT use `admin:manage`, `webhook:manage`, `tenant:manage`, or `compliance:review` — these don't exist in the enum and will always 403

## AKS Deployment (Production)
- ACR: `korenetsacr.azurecr.io`
- AKS cluster: `akskoreneet`
- Host: `api.korenet.cloud`
- Requires Azure CLI (`az`) and `kubectl` — not available on Devin VM by default
- See `.agents/skills/aks-deployment/SKILL.md` for full AKS deployment steps

## Common Issues
- If Docker build fails, ensure `requirements.txt` exists at repo root
- The API uses in-memory storage by default — data is lost on restart
- PostgreSQL connection via `KORENET_PG_CONNECTION_STRING` env var (from Azure Key Vault in production)
- SQLite fallback (`korenet.db`) may appear in repo root — do not commit it
