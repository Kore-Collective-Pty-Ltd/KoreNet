# MorrisonBank — Neobank (`morrisonbank.korenet.cloud`)

A complete, self-contained consumer neobank built on the KoreNet sovereign-stack
service conventions (structured JSON logging, correlation IDs, fail-fast startup,
hardened headers, shared-core health contract).

## What it does

- **Onboarding / KYC** — open an account in seconds; new customers get an
  Everyday (current) account, a Savings account, and a virtual Mastercard.
- **Multi-currency accounts** — ZAR, USD, EUR, GBP. Open additional accounts.
- **Cards** — issue virtual/physical cards; freeze / unfreeze / cancel; card spend.
- **Move money** — instant internal transfers and payments to saved payees.
- **Payees** — manage beneficiaries.
- **Transactions** — full statement view backed by a double-entry ledger.

## Architecture

| File | Responsibility |
|---|---|
| `bank_core.py` | Domain + thread-safe store + **double-entry ledger** (money in integer minor units). |
| `app.py` | Flask app: JWT auth, REST API (`/api/v1/*`), server-rendered UI (`/app/*`), health. |
| `ui.py` | Server-rendered HTML templates (modern dark UI). |

### Ledger invariant

Every value movement is a balanced posting whose legs net to exactly zero per
currency. A per-currency treasury account absorbs the contra leg for deposits and
outbound payments, so `GET /health/ready` reports `ledger_balanced: true` whenever
the books balance. **No real external money movement is performed** — outbound
payments settle against the internal treasury and are explicitly simulated.

## Run locally

```bash
cd services/morrisonbank
pip install -r requirements.txt
export MORRISONBANK_ENV=development          # enables a dev JWT secret + non-secure cookies
export MORRISONBANK_COOKIE_SECURE=0          # allow cookies over http for local testing
PORT=8090 python app.py
# open http://localhost:8090
```

Production requires `MORRISONBANK_JWT_SECRET` (the app refuses to start without it
when `MORRISONBANK_ENV` is not a dev/test value).

## API quickstart

```bash
BASE=http://localhost:8090
# Register (returns access_token + opened accounts + card)
curl -s $BASE/api/v1/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"sam@example.com","password":"hunter2hunter","full_name":"Sam Lee","currency":"ZAR"}'
# Login
TOKEN=$(curl -s $BASE/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"sam@example.com","password":"hunter2hunter"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
# Add money, then list accounts
curl -s $BASE/api/v1/me -H "Authorization: Bearer $TOKEN"
```

## Config

| Env var | Default | Notes |
|---|---|---|
| `MORRISONBANK_JWT_SECRET` | (required in prod) | Falls back to `KORENET_JWT_SECRET`, then a dev secret in dev. |
| `MORRISONBANK_ENV` | `development` | `production` enforces the JWT secret. |
| `MORRISONBANK_COOKIE_SECURE` | `1` | Set `0` for local http testing. |
| `MORRISONBANK_TOKEN_TTL_HOURS` | `12` | Session token lifetime. |
| `PORT` | `8080` | Listen port. |

## Deploy

`Dockerfile` + `k8s.yaml` deploy to AKS behind the nginx ingress at
`morrisonbank.korenet.cloud` (TLS via cert-manager / `wildcardcloudcert`).
The service is registered in `config/fleet/service-inventory.option3.yaml`.

> Single replica by default: the store is per-process/in-memory. Wire a shared
> Postgres and scale out before increasing replicas.
