# KoreNet Omega 20 — Incident Pattern Intelligence (IPI)

> Upgrade #23 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only incident-pattern intelligence layer that turns a raw incident
> history (which incidents hit which service/category, at what severity, when they
> started and when — if ever — they resolved) into explainable, LICK-signed
> intelligence: recurring-incident clusters with exact MTTR analytics, prevention-
> relevant pattern detection, and gated remediation runbook proposals.

## 1. Purpose

IPI answers "where do incidents keep recurring, what is driving our MTTR, which
clusters are chronic, and what prevention should we do next?" from an incident-
history snapshot. It clusters incidents by `service::category`, computes exact
MTTR metrics, ranks the biggest MTTR drivers, detects chronic recurrence, MTTR
regression, missing-runbook, alert-noise and single-point-of-failure patterns, and
proposes exactly one gated remediation runbook per pattern class.

## 2. Non-Goals

IPI is read-only and propose-only. It does **not** open incidents, resolve
incidents, attach automation, create or edit runbooks, tune alerts or escalate
anything on its own. No autonomous execution. No LLM in the hot path — the core is
fully deterministic. Its only outputs are a LICK-signed `PatternReport`, events,
and audit rows.

## 3. Architecture Overview

```mermaid
flowchart TD
  subgraph History
    T1[Incident-history snapshot]
    T2[Per-incident service / category / severity / start / resolve facts]
  end
  History -->|read-only snapshot| IPI
  subgraph IPI[omega20-incident-pattern-intelligence]
    R1[clustering.py MTTR analytics]
    R2[patterns.py pattern detection]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  IPI -->|LICK-signed report| Consumers[SRE / Copilot / Teams]
  IPI -->|events| SB[(sentinel-events)]
  IPI -->|errors| ERR[(korenet-infrastructure-errors)]
  IPI -->|audit| PG[(PostgreSQL incidentpattern)]
```

## 4. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven `IPI_*` settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; MTTR and rate values are `Decimal`. |
| `clustering.py` | `service::category` clustering + exact MTTR / recurrence / trend analytics. |
| `patterns.py` | Chronic-recurrence, MTTR-regression, no-runbook, alert-noise and SPOF detection. |
| `runbooks.py` | Propose-only add-automation / add-runbook / tune-alert / escalate-chronic runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only incident-history client (GET only, fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL `incidentpattern`). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 5. Data Model

Inputs: `IncidentHistory` (`capturedAt`, `source`, `incidents[]`) where each
`Incident` carries `id`, `service`, `category`, `severity`
(`LOW|MEDIUM|HIGH|CRITICAL`, default `MEDIUM`), `startedAt`, `resolvedAt`
(optional — absent means still open), `runbookLinked` (default `false`) and
`tags[]`. Outputs: `IncidentCluster`, `IncidentPattern`, `RunbookProposal`, and the
top-level `PatternReport` (LICK-signed). Every MTTR, recurrence-rate and
driver-score value is an exact `Decimal` quantized to four decimal places.

## 6. Clustering & MTTR Model

Incidents are grouped into clusters keyed by `service::category`. For each cluster
the engine computes, using exact `Decimal` arithmetic (never IEEE-754 floats):

| Metric | Definition |
|---|---|
| `occurrenceCount` | Total incidents in the cluster. |
| `resolvedCount` / `openCount` | Incidents with / without a valid `resolvedAt`. |
| `recurrenceRate` | `(occurrenceCount − 1) / occurrenceCount`, quantized 4 dp. |
| `meanMttrMinutes` | Mean of resolved MTTRs in minutes (`(resolvedAt − startedAt) / 60`). |
| `medianMttrMinutes` | Median of resolved MTTRs in minutes. |
| `mttrDriverScore` | `meanMttrMinutes × occurrenceCount` — cumulative incident-minutes. |
| `trend` | `IMPROVING` / `STABLE` / `WORSENING` (earlier vs later half of resolved MTTRs). |
| `hasRunbook` | `true` if any incident in the cluster is `runbookLinked`. |
| `severityBreakdown` | Count of incidents per severity. |
| `status` | `HEALTHY` / `DEGRADED` / `FAILING`. |

**Trend** compares the mean of the earlier half of chronological resolved MTTRs to
the later half against `IPI_TREND_TOLERANCE` (0.10): later above `earlier·(1+tol)`
⇒ `WORSENING`; below `earlier·(1−tol)` ⇒ `IMPROVING`; otherwise `STABLE`.

**Status classification:**

- **FAILING** — `occurrenceCount ≥ IPI_CHRONIC_THRESHOLD` (3) — the cluster is chronic.
- **DEGRADED** — `occurrenceCount ≥ IPI_RECURRING_THRESHOLD` (2) **or**
  `meanMttrMinutes ≥ IPI_MTTR_REGRESSION_MINUTES` (120).
- **HEALTHY** — otherwise.

Clusters are returned biggest-MTTR-driver-first (ties broken by cluster key).

## 7. Pattern Detection

`patterns.py` derives five prevention-relevant patterns from the computed clusters
and the raw incidents, ordered CRITICAL first.

| Pattern (`patternType`) | Trigger | Severity |
|---|---|---|
| `chronic_recurrence` | `occurrenceCount ≥ IPI_CHRONIC_THRESHOLD` (3) | `≥ 2×threshold` ⇒ CRITICAL; else HIGH |
| `mttr_regression` | `trend == WORSENING` **or** `meanMttrMinutes ≥ IPI_MTTR_REGRESSION_MINUTES` | `mean ≥ 2×floor` ⇒ CRITICAL; else HIGH |
| `no_runbook` | `occurrenceCount ≥ IPI_RECURRING_THRESHOLD` and `hasRunbook == false` | chronic ⇒ CRITICAL; else HIGH |
| `alert_noise` | `occurrenceCount ≥ IPI_ALERT_NOISE_THRESHOLD` (5) and LOW-severity share `≥ IPI_LOW_NOISE_SHARE` (0.80) | MEDIUM |
| `single_point_failure` | One service ≥ `IPI_RECURRING_THRESHOLD` incidents and share `≥ IPI_SPOF_DOMINANCE` (0.50) of the estate | `share ≥ 2×dominance` (capped 1.0) ⇒ CRITICAL; else HIGH |

## 8. Report Verdict

`allClustersHealthy` is true only when the history is non-empty and every cluster is
HEALTHY. `chronicCount` counts clusters at or above the chronic threshold;
`failingCount` counts FAILING clusters. A single FAILING cluster raises the emitted
`ipi.report` event severity to HIGH.

## 9. Severity Model

`LOW` · `MEDIUM` · `HIGH` · `CRITICAL`, assigned deterministically per pattern by
how far past the chronic threshold a cluster recurs, how severe the MTTR regression
is, whether a recurring cluster is chronic without a runbook, and how dominant a
single service's incident share is. No external model participates.

## 10. Propose-Only Runbooks

Every pattern class maps to exactly one gated remediation runbook. IPI emits only
`RunbookProposal` records; it never executes them.

| Runbook | Trigger pattern |
|---|---|
| `RB-IPI-ADD-AUTOMATION-001` | `chronic_recurrence` — attach automated remediation to a chronic cluster. |
| `RB-IPI-ADD-RUNBOOK-001` | `no_runbook` — link a runbook to a recurring cluster. |
| `RB-IPI-TUNE-ALERT-001` | `alert_noise` — tune thresholds on a noisy low-severity cluster. |
| `RB-IPI-ESCALATE-CHRONIC-001` | `mttr_regression` / `single_point_failure` — escalate for engineering review. |

Each proposal carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase and names
`runbooks_execute` as the execution tool. Proposals are de-duplicated per
`(target, runbook)` and capped by `IPI_MAX_PROPOSALS_PER_CLASS` (25). Execution is
out of band via the gated runbook executor + PNR preflight — nothing is
agent-liftable.

## 11. API Surface

REST: `POST /api/v1/incident-pattern/analyze`,
`GET /api/v1/incident-pattern/report`, `POST /api/v1/incident-pattern/clusters`,
`POST /api/v1/incident-pattern/patterns`, plus `/health`, `/readyz`. Optional
GraphQL at `/graphql`. Full contract in [openapi.yaml](openapi.yaml) and
[schema.graphql](schema.graphql). The full `PatternReport` (from `analyze` and
`report`) is LICK-signed; the lighter `clusters` and `patterns` responses return the
computed records without a signature.

## 12. MCP Server

`mcp-incident-pattern-intelligence-server` exposes read-only tools
(`ipi.getReport`, `ipi.analyze`, `ipi.clusters`, `ipi.patterns`) over stdio + HTTP
`/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 13. Event Model

Events → `sentinel-events` (subscription `korenet-ipi-consumer`), subject
`ipi.report`. Errors → `korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 14. Persistence

Optional PostgreSQL schema `incidentpattern` (append-only
`incidentpattern.pattern_report`). DDL in [postgres-schema.sql](postgres-schema.sql).
Writes are idempotent per correlation id (`ON CONFLICT (correlation_id) DO NOTHING`).
No connection string ⇒ store is a no-op (IPI stays fully functional as a pure
analyzer).

## 15. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 16. Observability (of IPI itself)

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, all-clusters-healthy %, chronic / failing-cluster trend, pattern & proposal
counts, error rate, per-route latency, and `/readyz`.

## 17. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Incident Pattern" model. See
[fabric-integration.md](fabric-integration.md).

## 18. Teams & Copilot

Recurring-incident, MTTR-driver, chronic-cluster and prevention cards plus
propose-only runbook phrases surface in Teams and Copilot. See
[teams-copilot-integration.md](teams-copilot-integration.md).