# AML ↔ Microsoft Fabric Integration

AML / Transaction Monitoring Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed aml intelligence. When persistence is
enabled, AML writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide aml analytics. AML performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| AML[omega30-aml-intelligence]
  AML -->|signed report| PG[(PostgreSQL aml.aml_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.aml_reports]
  Lakehouse --> Silver[silver.aml_node_pools / silver.aml_headroom]
  Silver --> Gold[gold.aml_posture]
  Gold --> PBI[Power BI: Platform AML / Transaction Monitoring]
  AML -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.aml_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.aml_reports` | Raw `aml.aml_report` rows (JSONB report + LICK signature). |
| Silver | `silver.aml_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.aml_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.aml_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); AML never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; AML identifiers are opaque workload/namespace/node-pool names.
