# Omega 20 #22 — Secret & Certificate Lifecycle Intelligence

Read-only, **PROPOSE-ONLY** intelligence for the lifecycle of secrets,
certificates, and keys across the KoreNet estate. It forecasts expiry, detects
rotation staleness, and flags exposure — then **proposes** governed runbooks. It
never rotates, renews, or revokes anything itself.

## What it does

| Dimension | Signal | State |
|---|---|---|
| Expiry | `days_to_expiry` vs `SEC_EXPIRY_WARN_DAYS` | `EXPIRED` (< 0), `EXPIRING` (0…warn) |
| Rotation staleness | `days_since_rotation / rotation_sla_days` (exact `Decimal`) vs `SEC_ROTATION_STALE_RATIO` | `ROTATION_STALE` |
| Exposure | `exposure_hits > 0` (seen in code/config/logs) | `EXPOSED` |

State precedence (most severe wins): `EXPOSED` → `EXPIRED` → `EXPIRING` →
`ROTATION_STALE` → `OK`. Severity: `EXPOSED`/`EXPIRED` = `CRITICAL`;
`EXPIRING`/`ROTATION_STALE` = `WARNING`; otherwise `OK`.

Every report is signed with a per-service **LICK** HMAC-SHA256 signature
(`NO_SIGNATURE_NO_TRUST`) — the engine refuses to emit an unsigned authoritative
report.

## PROPOSE-ONLY runbooks

| Runbook | Trigger | Action (human-gated) |
|---|---|---|
| `RB-SEC-ROTATE-SECRET-001` | secret/key expiring, expired, or rotation-stale | rotate |
| `RB-SEC-RENEW-CERT-001` | certificate expiring or expired | renew |
| `RB-SEC-REVOKE-EXPOSED-001` | any item exposed | revoke & re-issue |

Each proposal carries the exact confirmation phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>`. Execution happens only through the
governed **runbook-executor** after a human supplies that phrase and the PNR
preflight passes.

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | Readiness (LICK / persistence / bus / auth flags) |
| POST | `/api/v1/secrets/analyze` | Full LICK-signed report from a supplied snapshot |
| GET | `/api/v1/secrets/report` | Fetch upstream inventory + analyze |
| POST | `/api/v1/secrets/score` | Summary counts only |
| POST | `/api/v1/secrets/expiry` | Expiring/expired items + renewal proposals |
| POST | `/api/v1/secrets/exposure` | Exposed items + revoke proposals |
| POST/GET | `/graphql` | Strawberry GraphQL (`analyze`) |

See [openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## MCP tools (`mcp-secrets-intelligence-server`)

`sec_getReport`, `sec_analyze`, `sec_score`, `sec_expiryForecast`,
`sec_exposureScan` — all READ-ONLY / PROPOSE-ONLY over the HTTP surface, with
stdio + HTTP `/mcp` transports and EventBus error routing.

## Configuration

All settings use the `SEC_` prefix; production secrets come from Azure Key Vault
via Workload Identity. See [`.env.example`](../../../services/omega20/secrets-intelligence/.env.example).

Key knobs:

- `SEC_EXPIRY_WARN_DAYS` (default `30`)
- `SEC_ROTATION_STALE_RATIO` (default `1.0`)
- `SEC_DEFAULT_ROTATION_SLA_DAYS` (default `90`)
- `SEC_AUTH_ENFORCE` (fail-closed RS256 JWT when `true`)
- `SEC_LICK_KEY` (LICK signing key; `SEC_LICK_ALLOW_DEV_KEY` for local dev only)

## Data & events

- **Events** → `sentinel-events` (`sec.*`); consumer subscription `korenet-sec-consumer`.
- **Errors** → `korenet-infrastructure-errors` (fail-closed, never silent).
- **Persistence** → optional append-only `secrets.sec_report` (see [postgres-schema.sql](postgres-schema.sql)).

See [eventbus-schemas.json](eventbus-schemas.json),
[eventgrid-schemas.json](eventgrid-schemas.json),
[observability-dashboard.json](observability-dashboard.json),
[security-architecture.md](security-architecture.md),
[fabric-integration.md](fabric-integration.md), and
[teams-copilot-integration.md](teams-copilot-integration.md).

## Local development

```pwsh
$env:PATH="$env:USERPROFILE\.local\bin;"+$env:PATH
cd services/omega20/secrets-intelligence
python -m pip install -r requirements.txt
$env:SEC_LICK_ALLOW_DEV_KEY="true"
python -m pytest -q          # 16 tests
uvicorn sec.app:app --port 8080
```

## Guarantees

- Read-only. No secret material is ever accepted, logged, or stored — only
  non-sensitive lifecycle metadata.
- PROPOSE-ONLY. No rotation/renewal/revocation is performed.
- Fail-closed on missing LICK key, unverifiable JWT (when enforced), and
  unreachable/invalid upstream inventory.
- Exact `Decimal` arithmetic for all ratios.
