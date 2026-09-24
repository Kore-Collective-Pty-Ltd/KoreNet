# Counterparty ↔ Microsoft Fabric Integration

Counterparty & Credit Risk Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed cpty intelligence. When persistence is
enabled, Counterparty writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide cpty analytics. Counterparty performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| Counterparty[omega30-counterparty-intelligence]
  Counterparty -->|signed report| PG[(PostgreSQL cpty.cpty_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.cpty_reports]
  Lakehouse --> Silver[silver.cpty_node_pools / silver.cpty_headroom]
  Silver --> Gold[gold.cpty_posture]
  Gold --> PBI[Power BI: Platform Counterparty / Transaction Monitoring]
  Counterparty -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.cpty_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.cpty_reports` | Raw `cpty.cpty_report` rows (JSONB report + LICK signature). |
| Silver | `silver.cpty_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.cpty_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.cpty_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); Counterparty never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; Counterparty identifiers are opaque workload/namespace/node-pool names.
