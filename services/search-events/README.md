# KoreNet Search-Event Pipeline

Search activity observability and deterministic discovery catalog for Pipeline
Project domains. It records the **SEARCH_QUERY → SEARCH_RESULT | SEARCH_ERROR**
event chain, exposes real read-only catalog queries, and mutates no financial
state.

## Event chain

| Event | `eventType` | Severity | Extra fields |
|---|---|---|---|
| `SEARCH_QUERY` | `korenet.search.query.v1` | INFO | — |
| `SEARCH_RESULT` | `korenet.search.result.v1` | INFO | `resultCount` |
| `SEARCH_ERROR` | `korenet.search.error.v1` | HIGH | `error` |

Every envelope carries `correlationId`, `timestampUtc`, `domain`, `query`,
`source`, and `severity`. Publish failures route to
`korenet-infrastructure-errors` and never break the request path (fail-open:
the structured log is itself an auditable record).

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/search/query` | Emit `SEARCH_QUERY` (assigns `correlationId` if absent) |
| POST | `/api/v1/search/result` | Emit `SEARCH_RESULT` with `resultCount` |
| POST | `/api/v1/search/error` | Emit `SEARCH_ERROR` with `error` |
| GET | `/recent?limit=N` | Bounded in-memory audit ledger |
| GET | `/api/v1/search/catalog` | Search catalog export with per-domain evidence |
| GET | `/api/v1/search/catalog/membership` | Discovery catalog membership export |
| GET | `/api/v1/search/catalog/health` | Per-domain index and visibility health |
| GET | `/api/v1/search/catalog/query?query=...` | Read-only result validation |
| GET | `/status` | Service + bus configuration snapshot |
| GET | `/healthz` | Liveness |
| GET | `/readyz` | Readiness |

## Configuration (env)

| Variable | Default | Notes |
|---|---|---|
| `SEARCHEVENTS_CATALOG_PATH` | packaged Pipeline catalog | Validated JSON catalog path |
| `SERVICE_BUS_NAMESPACE_FQDN` | *(empty)* | Empty ⇒ fail-open log-only mode |
| `SEARCHEVENTS_TOPIC` | `search-events` | Primary stream topic |
| `SEARCHEVENTS_AUDIT_TOPIC` | `audit-events` | Audit stream topic |
| `SEARCHEVENTS_ERROR_TOPIC` | `korenet-infrastructure-errors` | Error routing |
| `SEARCHEVENTS_RECENT_CAPACITY` | `500` | Ledger cap |
| `SEARCHEVENTS_AUTH_ENFORCE` | `false` | JWT gate toggle |
| `KORENET_JWT_PUBLIC_KEY` | *(empty)* | RS256 verify key |

Secrets are provided at runtime via the Key Vault CSI driver / Workload
Identity — never baked into the image or committed.

## Local test

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```
