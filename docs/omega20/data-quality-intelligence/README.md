# KoreNet Omega 20 #14 — Data Quality Intelligence

Read-only / propose-only data-quality intelligence for the KoreNet platform.
Given a snapshot of datasets, it scores each dataset across five deterministic
dimensions and PROPOSES (never executes) remediation runbooks.

## What it does

| Dimension | Signal | Method |
|---|---|---|
| Freshness | `lastUpdatedMinutesAgo` vs `freshnessSlaMinutes` | linear decay past SLA |
| Completeness | Σ`nullCount` / (`rowCount`×columns) | null-ratio vs warn/ceiling |
| Volume | `rowCount` vs `expectedRowCount` | deviation vs tolerance |
| Dedupe | `duplicateCount` / `rowCount` | duplicate-ratio vs ceiling |
| Schema | `columns` vs `expectedColumns` | added / removed-required / type-changed |

The **quality score** is the exact-`Decimal` mean of the five dimension scores.
Dataset status: `HEALTHY` / `DEGRADED` / `FAILING`. A removed required column
always fails the dataset.

## Propose-only runbooks

| Runbook | Trigger |
|---|---|
| `RB-DQ-QUARANTINE-DATASET-001` | dataset FAILING |
| `RB-DQ-SCHEMA-RECONCILE-001` | any schema drift |
| `RB-DQ-DEDUPE-001` | duplicate ratio ≥ ceiling |
| `RB-DQ-BACKFILL-001` | stale or volume-deficient |

Each proposal carries the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>`. The
service executes nothing; the runbook executor enforces the confirmation phrase
plus the PNR preflight gate.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/readyz` | readiness (LICK / auth / persistence / upstream) |
| POST | `/api/v1/dataquality/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/dataquality/report` | analyze the live upstream snapshot |
| POST | `/api/v1/dataquality/score` | per-dataset dimension scoring |
| POST | `/api/v1/dataquality/schema` | schema-drift detection |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-data-quality-intelligence-server`)

`dq_getReport`, `dq_analyze`, `dq_score`, `dq_schema` — all READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- Read-only / propose-only; executes nothing.
- LICK-signed authoritative outputs (`NO_SIGNATURE_NO_TRUST`); fail-closed if
  the signing key is not provisioned.
- Exact `Decimal` arithmetic — no float drift.
- `correlationId` on every request/log/event; errors routed to
  `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `DQ_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega20/data-quality-intelligence/.env.example)
for the full knob set (freshness SLA, null-ratio warn/ceiling, volume tolerance,
duplicate ceiling, quality warn/fail scores).

## Test / lint

```bash
cd services/omega20/data-quality-intelligence
pip install -r requirements.txt pytest black isort
black --check dq tests && isort --check-only --profile black dq tests
DQ_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
