# Omega 20 #21 — Chaos / Resilience Intelligence

Read-only, **PROPOSE-ONLY** intelligence for the resilience of the KoreNet
service estate. It models blast radius across the dependency graph, detects
single points of failure, and flags stale resilience drills — then **proposes**
governed runbooks. It never changes replicas, decouples dependencies, or runs
drills itself.

## What it does

| Dimension | Signal | State |
|---|---|---|
| Blast radius | transitive dependents / fleet size (exact `Decimal`) vs warn/critical fractions | `HIGH_BLAST_RADIUS` |
| Single point of failure | not redundant (`replicas < min` or no PDB) **and** has dependents | `SPOF` |
| Drill staleness | `days_since_drill / drill_sla_days` (exact `Decimal`), or never drilled | `DRILL_STALE` |

State precedence (most severe wins): `SPOF` → `HIGH_BLAST_RADIUS` →
`DRILL_STALE` → `OK`. Severity: `SPOF` = `CRITICAL`; `HIGH_BLAST_RADIUS` =
`CRITICAL` at/above the critical fraction else `WARNING`; `DRILL_STALE` =
`WARNING`; otherwise `OK`.

**Blast radius** is computed as the reverse-dependency transitive closure: the
set of services that would fail if a given node fails.

Every report is signed with a per-service **LICK** HMAC-SHA256 signature
(`NO_SIGNATURE_NO_TRUST`) — the engine refuses to emit an unsigned report.

## PROPOSE-ONLY runbooks

| Runbook | Trigger | Action (human-gated) |
|---|---|---|
| `RB-RES-ADD-REDUNDANCY-001` | SPOF | add replicas + PodDisruptionBudget |
| `RB-RES-DECOUPLE-DEPENDENCY-001` | high blast radius | bulkhead / circuit-break / decouple |
| `RB-RES-SCHEDULE-DRILL-001` | drill stale | schedule a chaos/failover drill |

Each proposal carries the exact confirmation phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>`. Execution happens only through the
governed **runbook-executor** after a human supplies that phrase and the PNR
preflight passes.

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | Readiness (LICK / persistence / bus / auth flags) |
| POST | `/api/v1/resilience/analyze` | Full LICK-signed report from a supplied graph |
| GET | `/api/v1/resilience/report` | Fetch upstream topology + analyze |
| POST | `/api/v1/resilience/score` | Summary counts only |
| POST | `/api/v1/resilience/blast-radius` | Nodes ranked by blast radius + decouple proposals |
| POST | `/api/v1/resilience/spof` | SPOF nodes + add-redundancy proposals |
| POST/GET | `/graphql` | Strawberry GraphQL (`analyze`) |

See [openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## MCP tools (`mcp-resilience-intelligence-server`)

`res_getReport`, `res_analyze`, `res_score`, `res_blastRadius`, `res_spofScan`
— all READ-ONLY / PROPOSE-ONLY over the HTTP surface, with stdio + HTTP `/mcp`
transports and EventBus error routing.

## Configuration

All settings use the `RES2_` prefix (the `res/` prefix is taken by #18 Residency
Intelligence); production secrets come from Azure Key Vault via Workload
Identity. See [`.env.example`](../../../services/omega20/resilience-intelligence/.env.example).

Key knobs:

- `RES2_BLAST_RADIUS_WARN_FRACTION` (default `0.25`)
- `RES2_BLAST_RADIUS_CRITICAL_FRACTION` (default `0.50`)
- `RES2_DRILL_STALE_RATIO` (default `1.0`)
- `RES2_DEFAULT_DRILL_SLA_DAYS` (default `90`)
- `RES2_MIN_REPLICAS_FOR_REDUNDANCY` (default `2`)
- `RES2_AUTH_ENFORCE` (fail-closed RS256 JWT when `true`)
- `RES2_LICK_KEY` (LICK signing key; `RES2_LICK_ALLOW_DEV_KEY` for local dev only)

## Data & events

- **Events** → `sentinel-events` (`res2.*`); consumer subscription `korenet-res2-consumer`.
- **Errors** → `korenet-infrastructure-errors` (fail-closed, never silent).
- **Persistence** → optional append-only `resilience.res2_report` (see [postgres-schema.sql](postgres-schema.sql)).

See [eventbus-schemas.json](eventbus-schemas.json),
[eventgrid-schemas.json](eventgrid-schemas.json),
[observability-dashboard.json](observability-dashboard.json),
[security-architecture.md](security-architecture.md),
[fabric-integration.md](fabric-integration.md), and
[teams-copilot-integration.md](teams-copilot-integration.md).

## Local development

```pwsh
$env:PATH="$env:USERPROFILE\.local\bin;"+$env:PATH
cd services/omega20/resilience-intelligence
python -m pip install -r requirements.txt
$env:RES2_LICK_ALLOW_DEV_KEY="true"
python -m pytest -q          # 16 tests
uvicorn res2.app:app --port 8080
```

## Guarantees

- Read-only. Only non-sensitive topology/drill metadata is accepted.
- PROPOSE-ONLY. No redundancy changes, decoupling, or drills are performed.
- Fail-closed on missing LICK key, unverifiable JWT (when enforced), and
  unreachable/invalid upstream topology.
- Exact `Decimal` arithmetic for all fractions and ratios.
