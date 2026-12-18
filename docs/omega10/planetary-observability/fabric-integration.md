# POM — Microsoft Fabric Integration

This document is the **integration contract / design** for landing POM
observability intelligence in Microsoft Fabric. POM ships no Fabric IaC today;
the wiring below consumes POM's real outputs — the `sentinel-events`
`pom.report.generated` event stream and the persisted `pom.planetary_report`
JSONB reports — with no changes to the service.

```mermaid
flowchart LR
  POM[POM service] -->|pom.report.generated| SB[(Service Bus: sentinel-events)]
  POM -->|signed report JSONB| PG[(PostgreSQL pom.planetary_report)]
  SB --> ES[Fabric Eventstream]
  ES --> BRONZE[(Lakehouse Bronze: pom_report_raw)]
  PG -->|mirroring / copy| BRONZE
  BRONZE --> SILVER[(Silver: normalised facts)]
  SILVER --> GOLD[(Gold: rollups)]
  GOLD --> PBI[Power BI / FabricIQ semantic model]
```

## Medallion model

Bronze captures raw report envelopes; Silver flattens the signed report JSONB
into typed facts; Gold aggregates for reporting.

| Layer | Table | Source | Key columns |
|-------|-------|--------|-------------|
| Bronze | `pom_report_raw` | Eventstream `pom.report.generated` + `pom.planetary_report` | correlationId, generatedAt, report (JSON) |
| Silver | `pom_global_health` | report.globalHealth[] | correlationId, service, weightedHealth, worstRegion, status, regionCount |
| Silver | `pom_slo_burn` | report.sloBurn[] | correlationId, service, burnRate, budgetRemaining, breaching |
| Silver | `pom_anomaly` | report.anomalies[] | correlationId, regionId, service, metric, modifiedZ, severity |
| Silver | `pom_incident` | report.incidents[] | correlationId, service, regionCount, severity, meanHealth |
| Silver | `pom_latency_rollup` | report.latencyRollups[] | correlationId, service, weightedP95Ms, requestRateTotal |
| Gold | `pom_planetary_status_daily` | Silver | day, overallStatus, avg overallHealth, incident count |

## Eventstream wiring

Source: Service Bus topic `sentinel-events`. Filter `eventType == 'pom.report.generated'`.
Destination: Lakehouse Delta table `pom_report_raw`. Map `correlationId`,
`timestampUtc`, and the `data` object (overallStatus, incidents, anomalies,
proposals). A Fabric notebook flattens the full signed report from
`pom.planetary_report` (mirrored/copied) into the Silver tables above.

## FabricIQ / Power BI semantic model

- **Facts**: `pom_global_health`, `pom_slo_burn`, `pom_incident`, `pom_anomaly`, `pom_latency_rollup`.
- **Dimensions**: service, region, date, severity, status.
- **Measures**: avg weighted health, breaching-SLO count, incident count, anomaly count by metric, weighted p95 latency.
- **Natural-language questions** (FabricIQ): "which services are degraded across the most regions", "SLO burn rate by service last 24h", "critical planetary status events today".

> Integrity note: every report carries a LICK signature; the Bronze layer
> should retain `lickSignature` so downstream consumers can verify provenance.
