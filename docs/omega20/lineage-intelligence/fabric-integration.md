# Microsoft Fabric Integration - Data Lineage Intelligence (LIN)

> LIN mirrors its LICK-signed lineage reports into a Microsoft Fabric medallion
> lakehouse to power a Power BI "Platform Data Lineage" model. All Fabric writes go
> through the Fabric proxy gate; LICK signatures are verified before any promotion.

## 1. Data Flow

```mermaid
flowchart LR
  LIN[omega20-lineage-intelligence] -->|signed LineageReport| PG[(PostgreSQL lineage.lineage_report)]
  LIN -->|lin.report event| SB[(sentinel-events)]
  PG -->|fabric_execute gated ingest| BR[bronze.lin_reports]
  SB -->|eventstream| BR
  BR --> SR1[silver.lin_asset_lineage]
  BR --> SR2[silver.lin_gaps]
  SR1 --> GD[gold.lin_lineage_posture]
  SR2 --> GD
  GD --> PBI[Power BI: Platform Data Lineage]
```

## 2. Source of Record

The authoritative source is `lineage.lineage_report` (append-only, one row per
correlationId). The `sentinel-events` `lin.report` stream provides low-latency
signal; the Postgres table provides the durable, signed report body.

## 3. Medallion Layers

| Layer | Table | Content |
|---|---|---|
| Bronze | `bronze.lin_reports` | Raw signed `LineageReport` JSON as landed (correlationId, generatedAt, report, lick_signature). |
| Silver | `silver.lin_asset_lineage` | Flattened per-asset rows: assetId, name, assetType, owner, documented, inDegree, outDegree, downstreamImpact, upstreamDepth, isSource, isSink, isOrphan, isSinglePoint, stale, lineageScore, status, and the five dimension scores (documentation, connectivity, provenance, freshness, resilience). |
| Silver | `silver.lin_gaps` | Flattened gaps: assetId, gapType, severity, detail, correlationId. |
| Gold | `gold.lin_lineage_posture` | Aggregated posture: all-assets-ready %, failing count trend, orphan count trend, gap severity mix, status/gap-type breakdown, proposal counts by runbook. |

Lineage and dimension scores stay decimal strings through bronze/silver and are
cast to `DECIMAL` in gold - never floating point.

## 4. Gated Mutation Posture

Fabric mutations use `fabric_confirmRoute` then `fabric_execute` (Fabric proxy
gate). LIN never writes to Fabric directly from the hot path; promotion jobs read
the signed Postgres rows. Before promoting a report bronze->silver, the pipeline
verifies the LICK signature (`lin-lick-primary`) - unsigned or tamper-failing rows
are quarantined, never promoted.

## 5. Power BI Model

"Platform Data Lineage" surfaces: overall lineage-health posture, per-status and
per-asset-type readiness, orphan-source/sink and broken-lineage breakdown,
downstream-impact (blast-radius) heatmap, single-point-of-dependency list,
undocumented-asset backlog, and the propose-only runbook backlog (`RB-LIN-*`). No
execution controls exist in the report - it is read-only intelligence.
