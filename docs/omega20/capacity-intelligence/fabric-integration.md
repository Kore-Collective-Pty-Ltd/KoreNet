# CAP ↔ Microsoft Fabric Integration

Capacity & Scaling Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed capacity intelligence. When persistence is
enabled, CAP writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide capacity analytics. CAP performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| CAP[omega20-capacity-intelligence]
  CAP -->|signed report| PG[(PostgreSQL capacity.capacity_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.capacity_reports]
  Lakehouse --> Silver[silver.cap_node_pools / silver.cap_headroom]
  Silver --> Gold[gold.capacity_posture]
  Gold --> PBI[Power BI: Platform Capacity & Scaling]
  CAP -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.capacity_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.capacity_reports` | Raw `capacity.capacity_report` rows (JSONB report + LICK signature). |
| Silver | `silver.cap_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.cap_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.capacity_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); CAP never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; CAP identifiers are opaque workload/namespace/node-pool names.
