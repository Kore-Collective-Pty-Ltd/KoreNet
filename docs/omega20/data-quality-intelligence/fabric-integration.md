# CAP ↔ Microsoft Fabric Integration

Data Quality Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed data-quality intelligence. When persistence is
enabled, CAP writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide data-quality analytics. CAP performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| CAP[omega20-data-quality-intelligence]
  CAP -->|signed report| PG[(PostgreSQL dataquality.dq_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.dq_reports]
  Lakehouse --> Silver[silver.cap_node_pools / silver.cap_freshness]
  Silver --> Gold[gold.data-quality_posture]
  Gold --> PBI[Power BI: Platform Data Quality & Scaling]
  CAP -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.data-quality_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.dq_reports` | Raw `dataquality.dq_report` rows (JSONB report + LICK signature). |
| Silver | `silver.cap_node_pools` | Flattened data-source status (staleness, scale action, recommended nodes). |
| Silver | `silver.cap_freshness` | Flattened dataset freshness (utilisation, provisioning state). |
| Gold | `gold.data-quality_posture` | Rolling staleness trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); CAP never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; CAP identifiers are opaque workload/namespace/data-source names.
