# FRAUD ↔ Microsoft Fabric Integration

Fraud Pattern Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed fraud intelligence. When persistence is
enabled, FRAUD writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide fraud analytics. FRAUD performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| FRAUD[omega30-fraud-intelligence]
  FRAUD -->|signed report| PG[(PostgreSQL fraud.fraud_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.fraud_reports]
  Lakehouse --> Silver[silver.fraud_node_pools / silver.fraud_headroom]
  Silver --> Gold[gold.fraud_posture]
  Gold --> PBI[Power BI: Platform Fraud Pattern]
  FRAUD -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.fraud_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.fraud_reports` | Raw `fraud.fraud_report` rows (JSONB report + LICK signature). |
| Silver | `silver.fraud_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.fraud_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.fraud_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); FRAUD never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; FRAUD identifiers are opaque workload/namespace/node-pool names.
