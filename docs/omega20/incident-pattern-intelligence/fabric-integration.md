# Microsoft Fabric Integration — Incident Pattern Intelligence (IPI)

> IPI's signed `PatternReport` outputs flow into the KoreNet Fabric lakehouse for
> longitudinal incident-pattern analytics. All writes go through the governed
> Fabric proxy gate; LICK signatures are verified before any promotion.

## 1. Source of Truth

The authoritative store is PostgreSQL schema `incidentpattern`, table
`pattern_report` (append-only). Each row is a LICK-signed report snapshot with its
`report` JSONB body and `lick_signature`. Fabric never mutates this table; it only
reads it.

## 2. Governed Write Path

Any Fabric-side materialization that persists derived state passes through the
Fabric proxy:

1. `fabric_confirmRoute` — confirm the routing/lineage for the promotion.
2. `fabric_execute` — perform the gated write.

Reads for the medallion transforms use the read-only Postgres MCP surface
(`postgres.query`) against `incidentpattern.pattern_report`.

## 3. Medallion Model

```mermaid
flowchart LR
  PG[(incidentpattern.pattern_report)] --> B[bronze.ipi_reports]
  B --> S1[silver.ipi_cluster_metrics]
  B --> S2[silver.ipi_patterns]
  S1 --> G[gold.ipi_posture]
  S2 --> G
```

- **bronze.ipi_reports** — raw signed report rows (correlation_id, generated_at,
  counts, `report` JSONB, `lick_signature`). LICK signature verified on ingest;
  any row failing verification is quarantined, not promoted.
- **silver.ipi_cluster_metrics** — one row per cluster per report: clusterKey,
  service, category, occurrenceCount, recurrenceRate, meanMttrMinutes,
  medianMttrMinutes, mttrDriverScore, trend, hasRunbook, status. Decimal strings
  preserved as `DECIMAL(18,4)`.
- **silver.ipi_patterns** — one row per detected pattern: target, patternType,
  severity, detail, plus the mapped proposed runbookId.
- **gold.ipi_posture** — estate roll-up: chronic-cluster count, failing-cluster
  count, all-clusters-healthy ratio, MTTR-driver leaders, single-point-of-failure
  share, open-proposal count, over time.

## 4. LICK Verification Before Promotion

Bronze ingest recomputes the HMAC-SHA256 over the canonical report body (keyId
`ipi-lick-primary`) and compares to the stored `lick_signature`. Only verified
rows advance to silver/gold — `NO_SIGNATURE_NO_TRUST` holds inside the lakehouse.

## 5. Exact Arithmetic in the Lakehouse

MTTR, recurrence-rate and driver-score values remain exact `DECIMAL(18,4)` end to
end. No float casting is permitted in any transform.

## 6. Power BI Semantic Model

A **Platform Incident Pattern** model over `gold.ipi_posture` and
`silver.ipi_cluster_metrics` powers reporting: chronic-recurrence leaders, MTTR
regression watchlist, runbook-coverage gaps, single-point-of-failure share, and
open propose-only remediation count. Refresh is scheduled off the gold layer.

## 7. Boundaries

Fabric consumes IPI outputs for analytics only. It performs no remediation, opens
no incidents, and executes no runbooks. Proposed runbooks remain gated behind the
runbook executor confirmation phrase + PNR preflight.