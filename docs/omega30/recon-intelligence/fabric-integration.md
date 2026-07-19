# RECON ↔ Microsoft Fabric Integration

Settlement Reconciliation Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed recon intelligence. When persistence is
enabled, RECON writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide recon analytics. RECON performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| RECON[omega30-recon-intelligence]
  RECON -->|signed report| PG[(PostgreSQL recon.recon_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.recon_reports]
  Lakehouse --> Silver[silver.recon_node_pools / silver.recon_headroom]
  Silver --> Gold[gold.recon_posture]
  Gold --> PBI[Power BI: Platform Settlement Reconciliation]
  RECON -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.recon_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.recon_reports` | Raw `recon.recon_report` rows (JSONB report + LICK signature). |
| Silver | `silver.recon_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.recon_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.recon_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); RECON never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; RECON identifiers are opaque workload/namespace/node-pool names.
