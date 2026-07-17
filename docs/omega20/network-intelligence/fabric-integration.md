# NET ↔ Microsoft Fabric Integration

Network Path Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed network intelligence. When persistence is
enabled, NET writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide network analytics. NET performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| NET[omega20-network-intelligence]
  NET -->|signed report| PG[(PostgreSQL network.network_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.network_reports]
  Lakehouse --> Silver[silver.net_node_pools / silver.net_headroom]
  Silver --> Gold[gold.network_posture]
  Gold --> PBI[Power BI: Platform Network Path]
  NET -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.network_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.network_reports` | Raw `network.network_report` rows (JSONB report + LICK signature). |
| Silver | `silver.net_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.net_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.network_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); NET never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; NET identifiers are opaque workload/namespace/node-pool names.
