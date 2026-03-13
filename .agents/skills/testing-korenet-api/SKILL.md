# KoreNet API Testing

## Overview
Testing the KoreNet FastAPI server end-to-end: auth, payments, dashboard, and supporting endpoints.

## Server Startup
```bash
cd ~/repos/KoreNet && source .venv/bin/activate
uvicorn korenet_infrastructure.api.app:app --host 0.0.0.0 --port 8000
```

## Default Admin Credentials
- Username: `admin`
- Password: from env var `KORENET_ADMIN_PASSWORD`, defaults to `korenet-admin`
- A default admin user is auto-created on startup if no users exist (see `app.py` create_app)

## Auth Flow
1. Login: `POST /api/v1/auth/login` with `{"username":"admin","password":"korenet-admin"}`
2. Extract `access_token` from response
3. Use on protected endpoints: `Authorization: Bearer <token>`
4. API key auth also works via `X-API-Key` header

## Key Endpoints
- **Public (no auth):** `/api/v1/health`, `/api/v1/auth/login`, `/api/v1/auth/refresh`, `/dashboard`, `/dashboard/data`, `/api/docs`
- **Protected (need auth):** `/api/v1/payments` (GET/POST), `/api/v1/auth/users` (GET/POST), `/api/v1/auth/events`, `/api/v1/repair/scan`, `/api/v1/repair/fix/{kore_id}`
- **Read-only (currently no auth):** `/api/v1/monitoring/*`, `/api/v1/fx/*`, `/api/v1/swift/*`, `/api/v1/onboarding/*`, `/api/v1/topology/*`

## Payment Test (R10 Standard Bank → Capitec)
```bash
curl -s -X POST http://localhost:8000/api/v1/payments \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "sender_bic": "SBZAZAJJ",
    "receiver_bic": "[REDACTED SECRET]",
    "sender_name": "KoreNet Treasury",
    "beneficiary_name": "Capiteus Pty Ltd",
    "sender_account": "000123456789",
    "beneficiary_account": "1051305969",
    "amount": 10.0,
    "currency": "ZAR",
    "payment_type": "RTGS"
  }'
```
Expect: `state: FINAL_SETTLED`, `is_settled: true`, 31 state transitions.

Note: Use `receiver_bic` (not `beneficiary_bic`). The API auto-resolves `beneficiary_bic` as an alias but `receiver_bic` is the canonical field.

## Dashboard
- URL: `http://localhost:8000/dashboard`
- Dark themed, shows transaction feed, banking rail connector grid, state distribution chart
- WebSocket at `/ws/dashboard` may get 403 from CORS middleware — this is expected; the dashboard falls back to AJAX polling at `/dashboard/data` every 5 seconds
- Panels: Recent Transactions, Banking Rail Connectors (6 SA banks), State Distribution, Bank Onboarding, Payment Corridors, SWIFT gpi Trackers, Database Statistics, Monitoring & Alerting, FX & Multi-Currency Settlement, Authentication & Authorization, End-to-End Pipeline

## Known Gotchas
- WebSocket connections get 403 when CORS middleware is active — dashboard correctly falls back to AJAX polling
- Capitec branch code is `[REDACTED SECRET]` (not `450105`)
- `beneficiary_bic` is accepted but `receiver_bic` is the canonical payment request field
- 5 pre-existing test failures on main (mock DB signature mismatches) — not caused by new features
- Server runs in-memory by default (no PostgreSQL needed for local testing)
- `KORENET_JWT_SECRET` env var controls JWT secret; if unset, a random secret is generated per process (fine for single-worker testing)

## Running Tests
```bash
cd ~/repos/KoreNet && source .venv/bin/activate && python -m pytest -q
```

## Devin Secrets Needed
- None required for local testing (uses in-memory backend + default admin credentials)
- `KORENET_PG_CONNECTION_STRING` — needed only for PostgreSQL persistence testing (from Azure Key Vault)
- `KORENET_FX_API_KEY` — needed only for live FX rate feeds (Open Exchange Rates)
