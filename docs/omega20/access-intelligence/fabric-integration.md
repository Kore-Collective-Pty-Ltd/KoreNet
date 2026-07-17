# AEI ↔ Microsoft Fabric Integration

Access & Entitlement Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed access intelligence. When persistence is
enabled, AEI writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide access analytics. AEI performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| AEI[omega20-access-intelligence]
  AEI -->|signed report| PG[(PostgreSQL access.access_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.access_reports]
  Lakehouse --> Silver[silver.aei_node_pools / silver.aei_headroom]
  Silver --> Gold[gold.access_posture]
  Gold --> PBI[Power BI: Platform Access & Entitlement]
  AEI -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.access_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.access_reports` | Raw `access.access_report` rows (JSONB report + LICK signature). |
| Silver | `silver.aei_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.aei_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.access_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); AEI never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; AEI identifiers are opaque workload/namespace/node-pool names.
