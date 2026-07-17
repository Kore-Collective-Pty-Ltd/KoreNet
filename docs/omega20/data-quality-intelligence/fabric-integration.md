# DQ ↔ Microsoft Fabric Integration

Data Quality Intelligence is **read-only / propose-only**. It reads dataset and
column profiles and produces LICK-signed quality intelligence. When persistence
is enabled, DQ writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide data-quality analytics. DQ performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Profiles[Profile API - warehouse/lakehouse stats via KoreNet] -->|read snapshot| DQ[omega20-data-quality-intelligence]
  DQ -->|signed report| PG[(PostgreSQL dq.quality_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.dq_reports]
  Lakehouse --> Silver[silver.dq_freshness / silver.dq_anomalies]
  Silver --> Gold[gold.data_quality_posture]
  Gold --> PBI[Power BI: Platform Data Quality]
  DQ -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.dq_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.dq_reports` | Raw `dq.quality_report` rows (JSONB report + LICK signature). |
| Silver | `silver.dq_freshness` | Flattened freshness (dataset, age, staleness ratio, severity). |
| Silver | `silver.dq_anomalies` | Flattened column anomalies + schema drift (dataset, column, state). |
| Gold | `gold.data_quality_posture` | Rolling freshness SLA compliance, anomaly rate, drift frequency, completeness trend. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); DQ never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; DQ identifiers are opaque dataset/column names, never row values.
