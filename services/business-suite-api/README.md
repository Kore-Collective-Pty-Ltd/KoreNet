# KoreNet Business Suite API

Standalone unified API for the KoreNet Business Suite modules, so
`suite.korenet.cloud` (the Business Suite portal) renders live KPIs from one
service — shipped independently of the large core payment/settlement API image.

## Modules (all real, no stubs)

BPM · Workspace · Intranet · Neobank · Ticketing · HR · Accounting · Finance ·
Fleet · Driver · Suite aggregator · Project Management Office.

Each module exposes `/api/v1/<module>/dashboard` and `/api/v1/<module>/health`;
the aggregator exposes `/api/v1/suite`, `/api/v1/suite/health`,
`/api/v1/suite/cache`.

The routers are the real implementations from
`korenet_infrastructure.api.business_suite` — event-sourced `EntityStore` over
the audit-trail store, with the AGENTS.md volatile in-memory fallback when
`KORENET_SQL_CONNECTION_STRING` is unset. No financial execution occurs here.

## Endpoints

| Path | Purpose |
|---|---|
| `GET /api/v1/suite` | Module catalogue |
| `GET /api/v1/suite/health` | Aggregate health |
| `GET /api/v1/<module>/dashboard` | Per-module KPIs |
| `GET /healthz` / `GET /readyz` | K8s probes |

## Config

| Variable | Default | Notes |
|---|---|---|
| `PORT` | `8080` | Bind port |
| `KORENET_DEV_VOLATILE` | unset | `1` ⇒ in-memory persistence |
| `KORENET_SQL_CONNECTION_STRING` | unset | Key Vault/WI ⇒ Azure SQL-backed |

## Consumed by

`business-suite-portal` via `KORENET_API_BASE=http://business-suite-api:8080`.

## Local run

```bash
pip install -r requirements.txt
KORENET_DEV_VOLATILE=1 uvicorn app:app --port 8080
```
