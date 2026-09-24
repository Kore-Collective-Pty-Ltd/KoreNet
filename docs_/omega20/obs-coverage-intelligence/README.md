# KoreNet Omega 20 — Observability Coverage Intelligence (OBS)

> Upgrade #27 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only observability intelligence layer that turns a raw observability
> inventory (which services emit which signals) into explainable, LICK-signed
> intelligence — per-entity coverage scoring, coverage-gap and alerting-blindspot
> detection — and PROPOSES gated remediation actions. **It instruments nothing,
> pages nobody, and mutates no telemetry configuration.** Coverage scores are
> exact Decimal.

---

## 1. Executive Summary

KoreNet runs dozens of services, each of which should emit the six observability
signals (traces, metrics, logs, alerting, dashboards, health probes). OBS gives
platform / SRE engineers a single, auditable answer to "which services are we
actually watching, where are the blind spots, and what should we instrument
next?". It scores per-entity coverage across the six pillars, detects coverage
gaps and alerting blindspots, and PROPOSES add-tracing / add-alert-rule /
add-dashboard / backfill-logs runbooks for a human to confirm.

## 2. Problem Statement

- Observability posture is assumed, not measured; nobody knows the true coverage.
- Services ship without traces, structured logs, or an alert rule and nobody notices.
- Telemetry exists but nothing pages on it — a silent alerting blindspot.
- Alert rules and dashboards get wired to entities that emit no telemetry (orphans).
- "What should we instrument next?" is a guess without a signed, auditable basis.

## 3. Goals / Non-Goals

**Goals:** deterministic per-entity coverage scoring; gap and alerting-blindspot
detection; propose-only remediation runbooks; full auditability (LICK-signed,
correlationId, persisted); exact Decimal coverage scores.

**Non-Goals:** OBS does not instrument services, create alert rules or dashboards,
or ship logs. No autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Inventory
    T1[Observability inventory snapshot]
    T2[Per-entity signal-presence flags]
  end
  Inventory -->|read-only snapshot| OBS
  subgraph OBS[omega20-obs-coverage-intelligence]
    R1[coverage.py scoring]
    R2[gaps.py gap + blindspot detection]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  OBS -->|LICK-signed report| Consumers[SRE / Copilot / Teams]
  OBS -->|events| SB[(sentinel-events)]
  OBS -->|errors| ERR[(korenet-infrastructure-errors)]
  OBS -->|audit| PG[(PostgreSQL obscoverage)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; coverage scores are `Decimal`. |
| `coverage.py` | Weighted per-entity coverage scoring + status classification. |
| `gaps.py` | Gap, alerting-blindspot, dashboard, probe and orphan detection. |
| `runbooks.py` | Propose-only tracing/alert/dashboard/log-backfill runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only observability-inventory client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `ObservabilityInventory` (`capturedAt`, `source`, `entities[]`) where each
`ObservabilityEntity` carries `entityName`, `entityType`, `tier`, `sloLinked` and
the six signal-presence flags (`hasTraces`, `hasMetrics`, `hasLogs`,
`hasAlertRule`, `hasDashboard`, `hasHealthProbe`). Outputs: `EntityCoverage`
(with `PillarCoverage`), `CoverageGap`, `RunbookProposal`, and the top-level
`CoverageReport` (LICK-signed). Coverage scores are exact `Decimal` quantized to
four decimal places.

## 7. Coverage Scoring Model

The coverage score is a weighted sum of the six signals, exact `Decimal`,
quantized to 4 dp with `ROUND_HALF_UP`:

```
score = 0.25·traces + 0.25·metrics + 0.20·logs
      + 0.15·alerting + 0.10·dashboard + 0.05·probe
```

Weights are `OBS_WEIGHT_*` (default sum = 1.0). Status classification:

- **HEALTHY** — `score ≥ OBS_HEALTHY_FLOOR` (0.85) **and** all three core pillars
  (traces, metrics, logs) present **and** an alert rule present.
- **FAILING** — `score < OBS_DEGRADED_FLOOR` (0.50).
- **DEGRADED** — everything in between.

Entities are returned worst-score-first.

## 8. Gap & Blindspot Detection

`gaps.py` derives deterministic gaps, ordered CRITICAL → LOW. Tier-1 entities
(`tier1`, `tier-1`, `critical`, `gold`) escalate severity.

| Gap type (`gapType`) | Trigger | Severity |
|---|---|---|
| `missing_pillar` | A core pillar (traces / metrics / logs) is absent | 0 pillars present → CRITICAL (tier-1) / HIGH; else HIGH (tier-1) / MEDIUM |
| `alerting_blindspot` | Telemetry present but no alert rule (nothing pages) | CRITICAL (tier-1 or `sloLinked`) else HIGH |
| `dashboard_gap` | Telemetry present but no dashboard | MEDIUM (tier-1) else LOW |
| `probe_gap` | No health probe exposed | MEDIUM (tier-1) else LOW |
| `orphan_signal` | Alert rule / dashboard configured but no telemetry emitted | MEDIUM |

## 9. Report Verdict

`allEntitiesCovered` is true only when the inventory is non-empty and every entity
is HEALTHY. `failingCount` counts FAILING entities. A single FAILING entity raises
the emitted `obs.report` event severity to HIGH.

## 10. Severity Model

`LOW` · `MEDIUM` · `HIGH` · `CRITICAL`, assigned deterministically per gap by
pillar criticality, whether the entity is blind (zero telemetry), tier-1 status
and SLO linkage. No external model participates.

## 11. Propose-Only Runbooks

Only four gap classes map to a dedicated remediation runbook:

| Runbook | Trigger |
|---|---|
| `RB-OBS-ADD-TRACING-001` | `missing_pillar` (traces) — entity emits no distributed traces. |
| `RB-OBS-BACKFILL-LOGS-001` | `missing_pillar` (logs) — entity emits no structured logs. |
| `RB-OBS-ADD-ALERT-RULE-001` | `alerting_blindspot` — telemetry present, no alert rule. |
| `RB-OBS-ADD-DASHBOARD-001` | `dashboard_gap` — telemetry present, no dashboard. |

Missing-metrics pillars, probe gaps and orphan signals are surfaced as gaps but
have **no** dedicated runbook (a deliberate deviation). Each proposal carries the
exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Proposals are de-duplicated per
`(entity, runbook)` and capped by `OBS_MAX_PROPOSALS_PER_CLASS` (25). Execution is
out of band via the gated runbook executor + PNR preflight.

## 12. API Surface

REST: `/api/v1/obs-coverage/analyze`, `/report`, `/entities`, `/gaps`, plus
`/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 13. MCP Server

`mcp-obs-coverage-intelligence-server` exposes read-only tools (`obs.getReport`,
`obs.analyze`, `obs.entities`, `obs.gaps`) over stdio + HTTP `/mcp`. Every call is
correlationId-tagged; failures route to `korenet-infrastructure-errors`.

## 14. Event Model

Events → `sentinel-events` (subscription `korenet-obs-consumer`), subject
`obs.report`. Errors → `korenet-infrastructure-errors`, subject `obs.error.<code>`.
Contracts in [eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 15. Persistence

Optional PostgreSQL schema `obscoverage` (append-only `obscoverage.coverage_report`).
DDL in [postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is
a no-op (OBS stays fully functional as a pure analyzer).

## 16. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 17. Observability (of OBS itself)

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, all-entities-covered %, gap severity mix, failing-entity trend, error rate,
per-route latency, readiness.

## 18. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Observability Coverage" model. See
[fabric-integration.md](fabric-integration.md).

## 19. Teams & Copilot

Coverage-gap and alerting-blindspot cards plus propose-only runbook phrases surface
in Teams and Copilot. See [teams-copilot-integration.md](teams-copilot-integration.md).
