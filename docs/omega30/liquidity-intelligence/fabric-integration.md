# LIQ ↔ Microsoft Fabric Integration

Liquidity Risk Intelligence is **read-only / propose-only**. It reads a liquidity
snapshot (treasury / ALM positions) and produces LICK-signed liquidity risk
intelligence. When persistence is enabled, LIQ writes its own signed reports to
PostgreSQL, which mirrors into Microsoft Fabric for platform-wide liquidity
analytics. LIQ performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Liquidity metrics API - treasury / ALM positions via KoreNet] -->|read snapshot| LIQ[omega30-liquidity-intelligence]
  LIQ -->|signed report| PG[(PostgreSQL liquidity.liquidity_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.liquidity_reports]
  Lakehouse --> Silver[silver.liq_positions / silver.liq_ratios]
  Silver --> Gold[gold.liquidity_posture]
  Gold --> PBI[Power BI: Platform Liquidity Risk]
  LIQ -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.liquidity_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.liquidity_reports` | Raw `liquidity.liquidity_report` rows (JSONB report + LICK signature). |
| Silver | `silver.liq_positions` | Flattened per-position findings (status, breaches, watches, rationale). |
| Silver | `silver.liq_ratios` | Flattened LCR / NSFR / intraday headroom / HQLA shortfall / funding gap. |
| Gold | `gold.liquidity_posture` | Rolling LCR/NSFR trend, buffer-breach lead time, funding-gap magnitude, breach frequency by entity/currency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); LIQ never writes Fabric directly.
- Ratios and amounts are exact `NUMERIC`/Decimal end-to-end — no float drift in
  the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; LIQ identifiers are opaque entity/currency labels and aggregate balances.
