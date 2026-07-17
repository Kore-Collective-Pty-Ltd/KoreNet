# RES ↔ Microsoft Fabric Integration

Data Residency & Sovereignty Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed residency intelligence. When persistence is
enabled, RES writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide residency analytics. RES performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| RES[omega20-residency-intelligence]
  RES -->|signed report| PG[(PostgreSQL residency.residency_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.residency_reports]
  Lakehouse --> Silver[silver.res_node_pools / silver.res_headroom]
  Silver --> Gold[gold.residency_posture]
  Gold --> PBI[Power BI: Platform Data Residency & Sovereignty]
  RES -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.residency_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.residency_reports` | Raw `residency.residency_report` rows (JSONB report + LICK signature). |
| Silver | `silver.res_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.res_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.residency_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); RES never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; RES identifiers are opaque workload/namespace/node-pool names.
