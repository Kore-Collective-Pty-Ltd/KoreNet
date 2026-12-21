# API ↔ Microsoft Fabric Integration

API Contract Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed apicontract intelligence. When persistence is
enabled, API writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide apicontract analytics. API performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| API[omega20-api-contract-intelligence]
  API -->|signed report| PG[(PostgreSQL apicontract.apicontract_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.apicontract_reports]
  Lakehouse --> Silver[silver.api_node_pools / silver.api_headroom]
  Silver --> Gold[gold.apicontract_posture]
  Gold --> PBI[Power BI: Platform API Contract]
  API -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.apicontract_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.apicontract_reports` | Raw `apicontract.apicontract_report` rows (JSONB report + LICK signature). |
| Silver | `silver.api_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.api_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.apicontract_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); API never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; API identifiers are opaque workload/namespace/node-pool names.
