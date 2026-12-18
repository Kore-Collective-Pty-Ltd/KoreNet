# LIQ ↔ Microsoft Fabric Integration

Liquidity Risk Intelligence is **read-only / propose-only**. It reads cluster
metrics and produces LICK-signed liquidity intelligence. When persistence is
enabled, LIQ writes its own signed reports to PostgreSQL, which mirrors into
Microsoft Fabric for platform-wide liquidity analytics. LIQ performs no Fabric
writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - Azure Monitor / metrics-server via KoreNet] -->|read snapshot| LIQ[omega30-liquidity-intelligence]
  LIQ -->|signed report| PG[(PostgreSQL liquidity.liquidity_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.liquidity_reports]
  Lakehouse --> Silver[silver.liq_node_pools / silver.liq_headroom]
  Silver --> Gold[gold.liquidity_posture]
  Gold --> PBI[Power BI: Platform Liquidity Risk]
  LIQ -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.liquidity_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.liquidity_reports` | Raw `liquidity.liquidity_report` rows (JSONB report + LICK signature). |
| Silver | `silver.liq_node_pools` | Flattened node-pool status (saturation, scale action, recommended nodes). |
| Silver | `silver.liq_headroom` | Flattened workload headroom (utilisation, provisioning state). |
| Gold | `gold.liquidity_posture` | Rolling saturation trend, forecast-to-saturate lead time, rightsizing waste %, scale-event frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); LIQ never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; LIQ identifiers are opaque workload/namespace/node-pool names.
