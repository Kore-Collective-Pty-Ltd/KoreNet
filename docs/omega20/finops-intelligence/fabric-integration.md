# FIN ↔ Microsoft Fabric Integration

Platform FinOps Intelligence is **read-only / propose-only**. It reads cloud
cost + usage data and produces LICK-signed cost intelligence. When persistence
is enabled, FIN writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide cost analytics. FIN performs no Fabric writes
to operational state.

## Data flow

```mermaid
flowchart LR
  Cost[Cost/Usage API - Azure Cost Mgmt via KoreNet] -->|read snapshot| FIN[omega20-finops-intelligence]
  FIN -->|signed report| PG[(PostgreSQL finops.report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.finops_reports]
  Lakehouse --> Silver[silver.finops_rightsizing / silver.finops_anomalies]
  Silver --> Gold[gold.cost_efficiency]
  Gold --> PBI[Power BI: Platform Cost Efficiency]
  FIN -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.finops_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.finops_reports` | Raw `finops.report` rows (JSONB report + LICK signature). |
| Silver | `silver.finops_rightsizing` | Flattened rightsizing recs (resource, action, est saving). |
| Silver | `silver.finops_anomalies` | Flattened cost anomalies (service, deviation, severity). |
| Gold | `gold.cost_efficiency` | Rolling total cost, realised vs potential savings, waste %, commitment coverage trend. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); FIN never writes Fabric directly.
- Money is exact `NUMERIC`/Decimal end-to-end — no float rounding in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; resource identifiers are opaque cloud resource IDs.
