# SCI ↔ Microsoft Fabric Integration

Dependency & Supply-Chain Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed supplychain intelligence. When persistence is
enabled, SCI writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide supplychain analytics. SCI performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| SCI[omega20-supplychain-intelligence]
  SCI -->|signed report| PG[(PostgreSQL supplychain.supplychain_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.supplychain_reports]
  Lakehouse --> Silver[silver.sci_node_pools / silver.sci_headroom]
  Silver --> Gold[gold.supplychain_posture]
  Gold --> PBI[Power BI: Platform Dependency & Supply-Chain]
  SCI -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.supplychain_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.supplychain_reports` | Raw `supplychain.supplychain_report` rows (JSONB report + LICK signature). |
| Silver | `silver.sci_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.sci_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.supplychain_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); SCI never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; SCI identifiers are opaque workload/namespace/node-pool names.
