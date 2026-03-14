# Testing KoreNet API & Dashboard

## Prerequisites
- Python venv: `source .venv/bin/activate`
- Run tests: `python -m pytest -q` (expect 5 pre-existing failures in PG persistence/onboarding/topology tests)

## Starting the API Server
```bash
cd ~/repos/KoreNet
source .venv/bin/activate
python -c "from korenet_infrastructure.api.app import create_app; import uvicorn; app = create_app(); uvicorn.run(app, host='0.0.0.0', port=8000)"
```
- If port 8000 is in use: `fuser -k 8000/tcp`
- Health check: `curl http://localhost:8000/api/v1/health`

## Authentication
- Bootstrap admin is created automatically on first startup
- Default credentials: `admin` / value of `KORENET_ADMIN_PASSWORD` env var (defaults to `korenet-admin`)
- Login: `POST /api/v1/auth/login` with `{"username": "admin", "password": "korenet-admin"}`
- Use the returned `access_token` as `Authorization: Bearer <token>` header
- Admin has all permissions including `system:config`, `user:manage`, `payment:create`

## Dashboard
- URL: `http://localhost:8000/dashboard`
- Dashboard data feed (no auth): `http://localhost:8000/dashboard/data`
- Dashboard data feed (with auth): `http://localhost:8000/api/v1/dashboard/data`
- The `/dashboard/data` endpoint is the one the dashboard JS polls — it does NOT require auth

## Key API Endpoint Groups
- **Payments**: POST `/api/v1/payments` (requires `payment:create`)
- **Rate Limiter**: GET `/api/v1/rate-limit/check`, `/api/v1/rate-limit/dashboard`, POST `/api/v1/rate-limit/toggle`
- **Pipeline**: POST `/api/v1/pipeline/execute`, GET `/api/v1/pipeline/dashboard`
- **gRPC Client**: GET `/api/v1/grpc-client/metrics`, POST `/api/v1/grpc-client/health`
- **Webhooks**: GET `/api/v1/webhooks/deliveries/failed`, POST `/api/v1/webhooks/deliveries/{id}/retry`
- **Tenants**: GET `/api/v1/tenants/workspaces/list`
- **Compliance**: GET `/api/v1/compliance/charts/risk-distribution`, `/api/v1/compliance/charts/type-breakdown`

## Dashboard Panel Keys in /dashboard/data
The dashboard data JSON uses these keys for the new feature panels:
- `rate_limiter` (not `rate_limiting`)
- `pipeline` (not `pipeline_orchestrator`)
- `grpc_client` (not `grpc_client_sdk`)
- `compliance_reporting` (not `compliance`)
- `vault_operations`
- `webhooks`
- `tenants`
- `settlement_confirmations`

## Common Issues
- Port already in use: Kill with `fuser -k 8000/tcp` (note: `lsof` may not be available)
- Dashboard panels showing 0: This is expected on fresh start — data populates after API calls
- Rate limiter shows DISABLED: Someone toggled it off via POST `/api/v1/rate-limit/toggle?enabled=false`
- gRPC client shows READY (not CONNECTED): This is correct — status derives from `total_calls > 0 && error_rate < 1.0`

## Testing Payment Flow
To test a full payment through the pipeline:
```bash
curl -s -X POST http://localhost:8000/api/v1/pipeline/execute \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"amount": 10.0, "currency": "ZAR", "sender_bic": "SBZAZAJJ", "receiver_bic": "[REDACTED SECRET]"}'
```
Expect: 10-step pipeline execution (FX_RATE_CHECK through VISIBILITY_BROADCAST), status COMPLETED.

## Devin Secrets Needed
No secrets required for local testing. The bootstrap admin password defaults to `korenet-admin`.
For Azure PostgreSQL: `KORENET_PG_CONNECTION_STRING` (stored in Key Vault)
