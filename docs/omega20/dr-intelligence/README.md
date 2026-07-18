# KoreNet Omega 20 — Backup & DR Readiness Intelligence (DR)

> Upgrade #28 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only disaster-recovery intelligence layer that turns a raw DR inventory
> (which protected resources have which backup, replication, restore-drill and
> retention facts) into explainable, LICK-signed intelligence — per-resource
> readiness scoring across five DR dimensions plus readiness-gap detection — and
> PROPOSES gated remediation runbooks. **It triggers no backup, schedules no
> drill, provisions no replica, and mutates no backup configuration.** Readiness
> scores are exact `Decimal`.

---

## 1. Executive Summary

KoreNet protects dozens of resources (databases, indexes, caches, archives), each
of which should meet a backup-freshness, RPO, RTO, restore-drill and retention
posture appropriate to its tier. DR gives platform / SRE / continuity engineers a
single, auditable answer to "are we actually recoverable, where are the DR blind
spots, and what should we fix first?". It scores per-resource readiness across the
five DR dimensions, detects readiness gaps, and PROPOSES trigger-backup /
tighten-schedule / schedule-drill / add-replica / extend-retention runbooks for a
human to confirm.

## 2. Problem Statement

- Recoverability is assumed, not measured; nobody knows the true DR posture.
- Backups drift stale relative to their configured frequency and nobody notices.
- The implied recovery point silently exceeds the RPO target for a tier-1 resource.
- Resources with a tight RTO have no cross-region replica to fail over to.
- Restore drills are never run, or run once and never repeated — recoverability is
  never proven.
- Retention is quietly shorter than the compliance window requires.
- "What DR gap do we remediate next?" is a guess without a signed, auditable basis.

## 3. Goals / Non-Goals

**Goals:** deterministic per-resource readiness scoring; readiness-gap detection;
propose-only remediation runbooks; full auditability (LICK-signed, correlationId,
persisted); exact `Decimal` readiness scores.

**Non-Goals:** DR does not trigger backups, schedule drills, provision replicas,
tighten schedules or extend retention. No autonomous execution. No LLM in the hot
path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Inventory
    T1[DR inventory snapshot]
    T2[Per-resource backup / RPO / RTO / drill / retention facts]
  end
  Inventory -->|read-only snapshot| DR
  subgraph DR[omega20-dr-intelligence]
    R1[readiness.py scoring]
    R2[gaps.py gap detection]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  DR -->|LICK-signed report| Consumers[SRE / Copilot / Teams]
  DR -->|events| SB[(sentinel-events)]
  DR -->|errors| ERR[(korenet-infrastructure-errors)]
  DR -->|audit| PG[(PostgreSQL drreadiness)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven `DR_*` settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; readiness scores are `Decimal`. |
| `readiness.py` | Weighted five-dimension readiness scoring + status classification. |
| `gaps.py` | Stale-backup, RPO-breach, RTO-gap, drill and retention gap detection. |
| `runbooks.py` | Propose-only trigger-backup / tighten-schedule / schedule-drill / add-replica / extend-retention runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only DR-inventory client (GET only, fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL `drreadiness`). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `DrInventory` (`capturedAt`, `source`, `resources[]`) where each
`ProtectedResource` carries `resourceName`, `tier`, `lastBackupAt`,
`backupFrequencyHours`, `rpoTargetMinutes`, `rtoTargetMinutes`,
`lastRestoreDrillAt` (optional), `replicaRegion` (optional), `retentionDays` and
`retentionRequiredDays`. Outputs: `ResourceReadiness` (with `DimensionScores`),
`ReadinessGap`, `RunbookProposal`, and the top-level `ReadinessReport`
(LICK-signed). Readiness scores are exact `Decimal` quantized to four decimal
places.

## 7. Readiness Scoring Model

The readiness score is a weighted sum of the five DR dimensions, exact `Decimal`,
quantized to 4 dp with `ROUND_HALF_UP`:

```
score = 0.25·backupFreshness + 0.25·rpoCompliance + 0.20·rtoReadiness
      + 0.15·drillRecency + 0.15·retentionCompliance
```

Each dimension is clamped to `[0, 1]` and computed deterministically against an
injected `now` reference:

| Dimension | Formula | Notes |
|---|---|---|
| `backupFreshness` | `clamp((2·freq − ageHours) / freq)` | `freq ≤ 0` ⇒ 1.0. Full credit at age 0, zero at age ≥ 2·freq. |
| `rpoCompliance` | `clamp((2·target − impliedMinutes) / target)` | Implied RPO = backup age in minutes. `target ≤ 0` ⇒ 1 iff implied ≤ 0 else 0. |
| `rtoReadiness` | `clamp(0.6·hasReplica + 0.4·drillRecency)` | Replica presence weighted 0.6, proven drill 0.4. |
| `drillRecency` | `None ⇒ 0`; else `clamp((2·maxAge − ageDays) / maxAge)` | `maxAge` = `DR_DRILL_MAX_AGE_DAYS` (90). |
| `retentionCompliance` | `required ≤ 0 ⇒ 1`; else `clamp(days / required)` | Full credit once retention meets the required window. |

Weights are `DR_WEIGHT_*` (default sum = 1.0). Status classification:

- **HEALTHY** — `score ≥ DR_HEALTHY_FLOOR` (0.85) **and** all five dimensions equal
  exactly 1.0.
- **FAILING** — `score < DR_DEGRADED_FLOOR` (0.50).
- **DEGRADED** — everything in between.

Resources are returned worst-score-first (ties broken by resource name).

## 8. Gap Detection

`gaps.py` derives deterministic gaps purely from the computed `ResourceReadiness`
records, ordered CRITICAL → LOW. Tier-1 resources (`tier1`, `tier-1`, `critical`,
`gold`) escalate severity.

| Gap type (`gapType`) | Trigger | Severity |
|---|---|---|
| `stale_backup` | `backupFreshness < 1` | Freshness 0 → CRITICAL (tier-1) / HIGH; else HIGH (tier-1) / MEDIUM |
| `rpo_breach` | `rpoCompliance < 1` | CRITICAL (tier-1) / HIGH |
| `no_drill` | No restore drill recorded (`hasDrill == false`) | HIGH (tier-1) / MEDIUM |
| `stale_drill` | Drill recorded but `drillRecency < 1` | MEDIUM (tier-1) / LOW |
| `no_replica` | No replica region configured | Tight RTO (`rtoTargetMinutes ≤ 240`) → CRITICAL (tier-1) / HIGH; else MEDIUM (tier-1) / LOW |
| `rto_gap` | `rtoReadiness < DR_RTO_READY_FLOOR` (0.60) | HIGH (tier-1) / MEDIUM |
| `retention_short` | `retentionRequiredDays > 0` and `retentionDays < retentionRequiredDays` | HIGH (tier-1) / MEDIUM |

## 9. Report Verdict

`allResourcesReady` is true only when the inventory is non-empty and every resource
is HEALTHY. `failingCount` counts FAILING resources. A single FAILING resource
raises the emitted `dr.report` event severity to HIGH.

## 10. Severity Model

`LOW` · `MEDIUM` · `HIGH` · `CRITICAL`, assigned deterministically per gap by
dimension criticality, how severe the shortfall is (e.g. a zero backup-freshness),
whether the RTO target is tight, and tier-1 status. No external model participates.

## 11. Propose-Only Runbooks

Every gap class maps to exactly one gated remediation runbook. DR emits only
`RunbookProposal` records; it never executes them.

| Runbook | Trigger gap |
|---|---|
| `RB-DR-TRIGGER-BACKUP-001` | `stale_backup` — backup is stale relative to its frequency. |
| `RB-DR-TIGHTEN-SCHEDULE-001` | `rpo_breach` — implied recovery point exceeds the RPO target. |
| `RB-DR-SCHEDULE-DRILL-001` | `no_drill` / `stale_drill` — no or overdue restore drill. |
| `RB-DR-ADD-REPLICA-001` | `no_replica` / `rto_gap` — no replica / RTO readiness below floor. |
| `RB-DR-EXTEND-RETENTION-001` | `retention_short` — retention shorter than required. |

Each proposal carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Proposals
are de-duplicated per `(resource, runbook)` and capped by
`DR_MAX_PROPOSALS_PER_CLASS` (25). Execution is out of band via the gated runbook
executor + PNR preflight — nothing is agent-liftable.

## 12. API Surface

REST: `POST /api/v1/dr-readiness/analyze`, `GET /api/v1/dr-readiness/report`,
`POST /api/v1/dr-readiness/resources`, `POST /api/v1/dr-readiness/gaps`, plus
`/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql). The full
`ReadinessReport` (from `analyze` and `report`) is LICK-signed; the lighter
`resources` and `gaps` responses return the computed records without a signature.

## 13. MCP Server

`mcp-dr-intelligence-server` exposes read-only tools (`dr.getReport`, `dr.analyze`,
`dr.resources`, `dr.gaps`) over stdio + HTTP `/mcp`. Every call is
correlationId-tagged; failures route to `korenet-infrastructure-errors`.

## 14. Event Model

Events → `sentinel-events` (subscription `korenet-dr-consumer`), subject
`dr.report`. Errors → `korenet-infrastructure-errors`, subject `dr.error.<code>`.
Contracts in [eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 15. Persistence

Optional PostgreSQL schema `drreadiness` (append-only `drreadiness.readiness_report`).
DDL in [postgres-schema.sql](postgres-schema.sql). Writes are idempotent per
correlation id (`ON CONFLICT (correlation_id) DO NOTHING`). No connection string ⇒
store is a no-op (DR stays fully functional as a pure analyzer).

## 16. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 17. Observability (of DR itself)

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, all-resources-ready %, gap severity mix, failing-resource trend, error rate,
per-route latency, readiness.

## 18. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform DR Readiness" model. See
[fabric-integration.md](fabric-integration.md).

## 19. Teams & Copilot

Backup-freshness, RPO/RTO-gap and restore-drill cards plus propose-only runbook
phrases surface in Teams and Copilot. See
[teams-copilot-integration.md](teams-copilot-integration.md).
