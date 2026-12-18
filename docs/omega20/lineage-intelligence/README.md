# KoreNet Omega 20 - Data Lineage Intelligence (LIN)

> Upgrade #25 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only data-lineage intelligence layer that turns a raw lineage
> inventory (which data assets exist, and which directed edges connect upstream
> producers to downstream consumers) into explainable, LICK-signed intelligence -
> an end-to-end lineage graph, per-asset health scoring across five lineage
> dimensions, impact analysis and orphan-dataset detection - and PROPOSES gated
> remediation runbooks. **It archives no dataset, backfills no upstream, edits no
> lineage edge, and mutates no catalog.** Lineage scores are exact `Decimal`.

---

## 1. Executive Summary

KoreNet moves data through dozens of assets (tables, views, datasets, reports,
streams), each of which should have documented ownership, a connected lineage
graph, a verifiable provenance, fresh propagation and no fragile single points of
dependency. LIN gives platform / data / governance engineers a single, auditable
answer to "where does this data come from, what breaks if this asset changes, and
which orphan or broken-lineage datasets do we fix first?". It builds the directed
lineage graph, scores per-asset lineage health across five dimensions, computes
transitive downstream impact and upstream depth, detects lineage gaps, and
PROPOSES archive-orphan / backfill-upstream / deprecate-unused / document-lineage
runbooks for a human to confirm.

## 2. Problem Statement

- Lineage is assumed, not measured; nobody knows the true end-to-end graph.
- Orphan source datasets accumulate - assets with no upstream and no legitimate
  source type - and nobody notices.
- Sinks with no downstream consumers linger as dead, unused outputs.
- Lineage edges dangle: an asset references a producer or consumer that is absent
  from the inventory, so the graph is silently broken.
- Assets stay undocumented, so ownership and provenance are unknowable.
- A stale asset keeps propagating to downstream consumers.
- One asset is the sole upstream for many consumers - a single point of
  dependency - and its blast radius is unmeasured.
- "What lineage gap do we remediate next?" is a guess without a signed, auditable
  basis.

## 3. Goals / Non-Goals

**Goals:** deterministic end-to-end lineage graph construction; per-asset lineage
health scoring; impact analysis (downstream blast radius + upstream depth);
orphan-dataset and broken-lineage detection; propose-only remediation runbooks;
full auditability (LICK-signed, correlationId on every call/log/event).

**Non-Goals:** LIN executes nothing. It never archives an asset, never backfills a
missing upstream, never deprecates a dataset, never edits a lineage edge and never
mutates any catalog. It only PROPOSES gated runbooks a human must confirm.

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Inventory
    T1[Lineage inventory snapshot]
    T2[Assets + directed lineage edges]
  end
  Inventory -->|read-only snapshot| LIN
  subgraph LIN[omega20-lineage-intelligence]
    R1[graph.py graph + scoring]
    R2[gaps.py gap detection]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  LIN -->|LICK-signed report| Consumers[Data / Copilot / Teams]
  LIN -->|events| SB[(sentinel-events)]
  LIN -->|errors| ERR[(korenet-infrastructure-errors)]
  LIN -->|audit| PG[(PostgreSQL lineage)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven `LIN_*` settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; lineage scores are `Decimal`. |
| `graph.py` | Directed lineage-graph construction, degrees, transitive impact/depth, orphan + single-point classification, five-dimension scoring. |
| `gaps.py` | Orphan-source/sink, broken-lineage, undocumented, stale-propagation and single-point gap detection. |
| `runbooks.py` | Propose-only archive-orphan / backfill-upstream / deprecate-unused / document-lineage runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only lineage-inventory client (GET only, fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL `lineage`). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `LineageInventory` (`source`, `capturedAt`, `assets[]`, `edges[]`) where
each `DataAsset` carries `assetId`, `name`, `assetType` (default `dataset`),
`owner` (optional), `documented`, `description` (optional) and `lastUpdatedAt`
(optional), and each `LineageEdge` carries `upstream`, `downstream` and `job`
(optional). The impact endpoint accepts an `ImpactRequest` (`inventory` +
optional `assetIds[]` filter). Outputs: `AssetLineage` (with `DimensionScores`),
`LineageGap`, `RunbookProposal`, and the top-level `LineageReport` (LICK-signed).
Lineage scores are exact `Decimal` quantized to four decimal places.

## 7. Lineage Scoring Model

The lineage score is a weighted sum of the five lineage dimensions, exact
`Decimal`, quantized to 4 dp with `ROUND_HALF_UP`:

```
score = 0.25 * documentation + 0.20 * connectivity + 0.25 * provenance
      + 0.15 * freshness + 0.15 * resilience
```

Each dimension is clamped to `[0, 1]` and computed deterministically against an
injected `now` reference:

| Dimension | Formula | Notes |
|---|---|---|
| `documentation` | `documented ? 1 : 0` | Full credit only when the asset is documented. |
| `connectivity` | `(orphanSource or orphanSink) ? 0 : 1` | Zero for orphan (disconnected) assets. |
| `provenance` | `(sourceType or inDegree >= 1) ? 1 : 0` | Recognised source type or at least one upstream producer. |
| `freshness` | `lastUpdatedAt == None ? 0 : clamp((2 * maxAge - ageHours) / maxAge)` | `maxAge` = `LIN_STALE_MAX_AGE_HOURS` (72). Full credit at age 0, zero at age >= 2 * maxAge. |
| `resilience` | `isSinglePoint ? 0 : 1` | Zero when the asset is a single point of dependency. |

Recognised source types (no upstream expected): `source`, `external`,
`ingestion`, `stream`, `feed`. Recognised terminal types (no downstream
expected): `report`, `dashboard`, `export`, `extract`. Weights are `LIN_WEIGHT_*`
(default sum = 1.0). Status classification:

- **HEALTHY** - `score >= LIN_HEALTHY_FLOOR` (0.85) **and** all five dimensions
  equal exactly 1.0.
- **FAILING** - `score < LIN_DEGRADED_FLOOR` (0.50).
- **DEGRADED** - everything in between.

Assets are returned worst-score-first (ties broken by asset id).

## 8. Impact Analysis

`graph.py` computes, per asset, the `inDegree` and `outDegree` (present-only
edges), the transitive `downstreamImpact` (distinct reachable downstream nodes)
and `upstreamDepth` (distinct reachable upstream nodes) via depth-first closure.
`isSinglePoint` is true when `outDegree >= LIN_SINGLE_POINT_MIN_CONSUMERS` (3) and
every immediate consumer has `inDegree == 1` (i.e. the asset is their sole
upstream). The `POST /api/v1/lineage/impact` endpoint returns, per selected asset,
`downstreamImpact`, `upstreamDepth`, `immediateDownstream`, `isSinglePoint`,
`isOrphan` and `status`.

## 9. Report Verdict

`allAssetsReady` is true only when every asset is HEALTHY. `failingCount` counts
FAILING assets. `orphanCount` counts assets flagged as orphan sources or sinks. A
single FAILING asset raises the emitted `lin.report` event severity to HIGH.

## 10. Severity Model

`LOW` . `MEDIUM` . `HIGH` . `CRITICAL`, assigned deterministically per gap by gap
class and blast radius. A gap is *high-impact* when the asset's transitive
`downstreamImpact >= LIN_HIGH_IMPACT_THRESHOLD` (5), which escalates severity. No
external model participates.

## 11. Gap Detection

`gaps.py` derives deterministic gaps purely from the scored lineage graph, ordered
CRITICAL -> LOW (ties broken by asset id).

| Gap type (`gapType`) | Trigger | Severity |
|---|---|---|
| `orphan_source` | No upstream edge and type is not a recognised source | High-impact -> CRITICAL; else HIGH |
| `orphan_sink` | No downstream edge and type is not a recognised terminal | `inDegree >= 1` -> HIGH; else MEDIUM |
| `broken_lineage` | Asset references a neighbour absent from the inventory (dangling edge) | CRITICAL |
| `undocumented` | `documented == false` | High-impact -> MEDIUM; else LOW |
| `stale_propagation` | Stale (`freshness < 1`) and `outDegree > 0` | High-impact -> HIGH; else MEDIUM |
| `single_point_dependency` | `isSinglePoint == true` | High-impact -> CRITICAL; else HIGH |

## 12. Propose-Only Runbooks

Every remediable gap class maps to exactly one gated remediation runbook. LIN
emits only `RunbookProposal` records; it never executes them. `stale_propagation`
and `single_point_dependency` are advisory only and intentionally have no
automated remediation runbook.

| Runbook | Trigger gap |
|---|---|
| `RB-LIN-ARCHIVE-ORPHAN-001` | `orphan_source` - candidate orphan dataset with no upstream lineage. |
| `RB-LIN-DEPRECATE-UNUSED-001` | `orphan_sink` - unused sink with no downstream consumers. |
| `RB-LIN-BACKFILL-UPSTREAM-001` | `broken_lineage` - dangling edge references a missing neighbour. |
| `RB-LIN-DOCUMENT-LINEAGE-001` | `undocumented` - lineage and ownership metadata incomplete. |

Each proposal carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Proposals
are de-duplicated per `(asset, runbook)` and capped by
`LIN_MAX_PROPOSALS_PER_CLASS` (25). Execution is out of band via the gated runbook
executor + PNR preflight - nothing is agent-liftable.

## 13. API Surface

REST: `POST /api/v1/lineage/analyze`, `GET /api/v1/lineage/report`,
`POST /api/v1/lineage/graph`, `POST /api/v1/lineage/impact`, plus `/health`,
`/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql). The full
`LineageReport` (from `analyze` and `report`) is LICK-signed; the lighter `graph`
and `impact` responses return the computed graph/impact records without a
signature.

## 14. MCP Server

`mcp-lineage-intelligence-server` exposes read-only tools (`lin.getReport`,
`lin.analyze`, `lin.graph`, `lin.impact`) over stdio + HTTP `/mcp`. Every call is
correlationId-tagged; failures route to `korenet-infrastructure-errors`. None can
archive an asset, backfill an upstream, deprecate a dataset or execute any runbook.

## 15. Event Model

Events -> `sentinel-events` (subscription `korenet-lin-consumer`), subject
`lin.report`. Errors -> `korenet-infrastructure-errors`, subject
`lin.error.<code>`. Contracts in [eventgrid-schemas.json](eventgrid-schemas.json)
and [eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `lineage` (append-only `lineage.lineage_report`). DDL
in [postgres-schema.sql](postgres-schema.sql). Writes are idempotent per
correlation id (`ON CONFLICT (correlation_id) DO NOTHING`). No connection string =>
store is a no-op (LIN stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability (of LIN itself)

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, all-assets-ready %, orphan-count trend, failing-asset trend, gap/proposal
mix, error rate, per-route latency, readiness.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze->silver->gold) feeding a
Power BI "Platform Data Lineage" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams & Copilot

Lineage-graph, impact-analysis and orphan-dataset cards plus propose-only runbook
phrases surface in Teams and Copilot. See
[teams-copilot-integration.md](teams-copilot-integration.md).
