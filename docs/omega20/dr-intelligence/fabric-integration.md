# Microsoft Fabric Integration — Backup & DR Readiness Intelligence (DR)

> DR mirrors its LICK-signed readiness reports into a Microsoft Fabric medallion
> lakehouse to power a Power BI "Platform DR Readiness" model. All Fabric writes go
> through the Fabric proxy gate; LICK signatures are verified before any promotion.

## 1. Data Flow

```mermaid
flowchart LR
  DR[omega20-dr-intelligence] -->|signed ReadinessReport| PG[(PostgreSQL drreadiness.readiness_report)]
  DR -->|dr.report event| SB[(sentinel-events)]
  PG -->|fabric_execute gated ingest| BR[bronze.dr_reports]
  SB -->|eventstream| BR
  BR --> SR1[silver.dr_resource_readiness]
  BR --> SR2[silver.dr_gaps]
  SR1 --> GD[gold.dr_posture]
  SR2 --> GD
  GD --> PBI[Power BI: Platform DR Readiness]
```

## 2. Source of Record

The authoritative source is `drreadiness.readiness_report` (append-only, one row
per correlationId). The `sentinel-events` `dr.report` stream provides low-latency
signal; the Postgres table provides the durable, signed report body.

## 3. Medallion Layers

| Layer | Table | Content |
|---|---|---|
| Bronze | `bronze.dr_reports` | Raw signed `ReadinessReport` JSON as landed (correlationId, generatedAt, report, lick_signature). |
| Silver | `silver.dr_resource_readiness` | Flattened per-resource rows: resourceName, tier, readinessScore, status, the five dimension scores, backupAgeHours, impliedRpoMinutes, drillAgeDays, hasReplica, hasDrill, retentionDays, retentionRequiredDays. |
| Silver | `silver.dr_gaps` | Flattened gaps: resourceName, gapType, dimension, severity, detail, correlationId. |
| Gold | `gold.dr_posture` | Aggregated posture: all-resources-ready %, failing count trend, gap severity mix, per-tier readiness, proposal counts by runbook. |

Readiness and dimension scores stay decimal strings through bronze/silver and are
cast to `DECIMAL` in gold — never floating point.

## 4. Gated Mutation Posture

Fabric mutations use `fabric_confirmRoute` then `fabric_execute` (Fabric proxy
gate). DR never writes to Fabric directly from the hot path; promotion jobs read
the signed Postgres rows. Before promoting a report bronze→silver, the pipeline
verifies the LICK signature (`dr-lick-primary`) — unsigned or tamper-failing rows
are quarantined, never promoted.

## 5. Power BI Model

"Platform DR Readiness" surfaces: overall recoverability posture, per-tier
readiness heatmap, backup-freshness and RPO/RTO gap breakdown, restore-drill
coverage, retention-shortfall list, and the propose-only runbook backlog
(`RB-DR-*`). No execution controls exist in the report — it is read-only
intelligence.
