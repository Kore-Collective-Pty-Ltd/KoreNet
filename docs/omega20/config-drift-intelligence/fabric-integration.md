# CFG ↔ Microsoft Fabric Integration

Config Drift Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed configdrift intelligence. When persistence is
enabled, CFG writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide configdrift analytics. CFG performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| CFG[omega20-config-drift-intelligence]
  CFG -->|signed report| PG[(PostgreSQL configdrift.configdrift_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.configdrift_reports]
  Lakehouse --> Silver[silver.cfg_node_pools / silver.cfg_headroom]
  Silver --> Gold[gold.configdrift_posture]
  Gold --> PBI[Power BI: Platform Config Drift]
  CFG -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.configdrift_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.configdrift_reports` | Raw `configdrift.configdrift_report` rows (JSONB report + LICK signature). |
| Silver | `silver.cfg_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.cfg_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.configdrift_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); CFG never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; CFG identifiers are opaque workload/namespace/node-pool names.
