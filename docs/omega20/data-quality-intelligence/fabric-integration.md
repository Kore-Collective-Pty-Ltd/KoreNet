# DQ ↔ Microsoft Fabric Integration

Data Quality Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed dataquality intelligence. When persistence is
enabled, DQ writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide dataquality analytics. DQ performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| DQ[omega20-data-quality-intelligence]
  DQ -->|signed report| PG[(PostgreSQL dataquality.dataquality_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.dataquality_reports]
  Lakehouse --> Silver[silver.dq_node_pools / silver.dq_headroom]
  Silver --> Gold[gold.dataquality_posture]
  Gold --> PBI[Power BI: Platform Data Quality]
  DQ -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.dataquality_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.dataquality_reports` | Raw `dataquality.dataquality_report` rows (JSONB report + LICK signature). |
| Silver | `silver.dq_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.dq_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.dataquality_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); DQ never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; DQ identifiers are opaque workload/namespace/node-pool names.
