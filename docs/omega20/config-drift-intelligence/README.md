# Omega 20 #29 — Config Drift Intelligence

Read-only, **PROPOSE-ONLY** intelligence for configuration drift across the
KoreNet k8s/IaC estate. It diffs each resource's **desired** (source-of-truth)
state against its **actual** (in-cluster) state, flags **sensitive-field** drift,
detects **unmanaged** (non-IaC) resources, and tracks **reconcile staleness** —
then **proposes** governed runbooks. It never reconciles, applies, or imports
anything itself.

## What it does

| Dimension | Signal | State |
|---|---|---|
| Drift | desired vs actual field diff (drifted / total, exact `Decimal`) | `DRIFTED` |
| Sensitive drift | a security-sensitive field (image/replicas/securityContext/…) drifted | escalates `DRIFTED` to `CRITICAL` |
| Unmanaged | `managed_by` ∈ {manual, none, unmanaged} | `UNMANAGED` |
| Reconcile staleness | `days_since_reconcile / reconcile_sla_days` (exact `Decimal`), or never reconciled | `RECONCILE_STALE` |

State precedence (most severe wins): `UNMANAGED` (no IaC ownership) → `DRIFTED` →
`RECONCILE_STALE` → `OK`. Severity: `DRIFTED` = `CRITICAL` if a sensitive field
drifted or the drift fraction ≥ the critical threshold, else `WARNING`;
`UNMANAGED` / `RECONCILE_STALE` = `WARNING`; otherwise `OK`.

Resources are compared as flattened **dotted-key → string-value** maps for
deterministic diffing; each field diff is classified `CHANGED` / `MISSING`
(in desired, absent from actual) / `EXTRA` (in actual, absent from desired).

Every report is signed with a per-service **LICK** HMAC-SHA256 signature
(`NO_SIGNATURE_NO_TRUST`) — the engine refuses to emit an unsigned report.

## PROPOSE-ONLY runbooks

| Runbook | Trigger | Action (human-gated) |
|---|---|---|
| `RB-CFG-RECONCILE-001` | drifted | reapply the desired IaC definition |
| `RB-CFG-IMPORT-TO-IAC-001` | unmanaged | import the resource into the IaC repo |
| `RB-CFG-SCHEDULE-RECONCILE-001` | reconcile stale | schedule a reconcile pass |

Each proposal carries the exact confirmation phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>`. Execution happens only through the
governed **runbook-executor** after a human supplies that phrase and the PNR
preflight passes.

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | Readiness (LICK / persistence / bus / auth flags) |
| POST | `/api/v1/configdrift/analyze` | Full LICK-signed report from a supplied snapshot |
| GET | `/api/v1/configdrift/report` | Fetch upstream config snapshot + analyze |
| POST | `/api/v1/configdrift/score` | Summary counts only |
| POST | `/api/v1/configdrift/drift` | Drifted resources ranked (sensitive first) + reconcile proposals |
| POST | `/api/v1/configdrift/unmanaged` | Unmanaged resources + import proposals |
| POST/GET | `/graphql` | Strawberry GraphQL (`analyze`) |

See [openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## MCP tools (`mcp-config-drift-intelligence-server`)

`cfg_getReport`, `cfg_analyze`, `cfg_score`, `cfg_driftRanking`,
`cfg_unmanagedScan` — all READ-ONLY / PROPOSE-ONLY over the HTTP surface, with
stdio + HTTP `/mcp` transports and EventBus error routing.

## Configuration

All settings use the `CFG_` prefix; production secrets come from Azure Key Vault
via Workload Identity. See [`.env.example`](../../../services/omega20/config-drift-intelligence/.env.example).

Key knobs:

- `CFG_DRIFT_WARN_FRACTION` (default `0.10`)
- `CFG_DRIFT_CRITICAL_FRACTION` (default `0.30`)
- `CFG_RECONCILE_STALE_RATIO` (default `1.0`)
- `CFG_DEFAULT_RECONCILE_SLA_DAYS` (default `7`)
- `CFG_SENSITIVE_FIELDS` (dotted paths whose drift is always `CRITICAL`)
- `CFG_UNMANAGED_MARKERS` (managed_by values treated as non-IaC)
- `CFG_AUTH_ENFORCE` (fail-closed RS256 JWT when `true`)
- `CFG_LICK_KEY` (LICK signing key; `CFG_LICK_ALLOW_DEV_KEY` for local dev only)

## Data & events

- **Events** → `sentinel-events` (`cfg.*`); consumer subscription `korenet-cfg-consumer`.
- **Errors** → `korenet-infrastructure-errors` (fail-closed, never silent).
- **Persistence** → optional append-only `config_drift.cfg_report` (see [postgres-schema.sql](postgres-schema.sql)).

See [eventbus-schemas.json](eventbus-schemas.json),
[eventgrid-schemas.json](eventgrid-schemas.json),
[observability-dashboard.json](observability-dashboard.json),
[security-architecture.md](security-architecture.md),
[fabric-integration.md](fabric-integration.md), and
[teams-copilot-integration.md](teams-copilot-integration.md).

## Local development

```pwsh
$env:PATH="$env:USERPROFILE\.local\bin;"+$env:PATH
cd services/omega20/config-drift-intelligence
python -m pip install -r requirements.txt
$env:CFG_LICK_ALLOW_DEV_KEY="true"
python -m pytest -q          # 18 tests
uvicorn cfg.app:app --port 8080
```

## Guarantees

- Read-only. Only non-sensitive config field maps are accepted — never secret
  material.
- PROPOSE-ONLY. No reconcile, apply, or import is performed.
- Fail-closed on missing LICK key, unverifiable JWT (when enforced), and
  unreachable/invalid upstream config.
- Exact `Decimal` arithmetic for all fractions and ratios.
