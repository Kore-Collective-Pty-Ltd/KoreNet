# TEI ↔ Microsoft Fabric Integration

Sovereign Treasury Efficiency Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed treasuryefficiency intelligence. When persistence is
enabled, TEI writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide treasuryefficiency analytics. TEI performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| TEI[omega20-treasury-efficiency-intelligence]
  TEI -->|signed report| PG[(PostgreSQL treasuryefficiency.treasuryefficiency_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.treasuryefficiency_reports]
  Lakehouse --> Silver[silver.tei_node_pools / silver.tei_headroom]
  Silver --> Gold[gold.treasuryefficiency_posture]
  Gold --> PBI[Power BI: Platform Treasury Efficiency]
  TEI -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.treasuryefficiency_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.treasuryefficiency_reports` | Raw `treasuryefficiency.treasuryefficiency_report` rows (JSONB report + LICK signature). |
| Silver | `silver.tei_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.tei_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.treasuryefficiency_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); TEI never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; TEI identifiers are opaque workload/namespace/node-pool names.
