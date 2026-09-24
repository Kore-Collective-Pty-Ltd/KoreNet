# SLO ↔ Microsoft Fabric Integration

SLO / Error-Budget Intelligence is **read-only / propose-only**. It reads SLI /
telemetry data and produces LICK-signed reliability intelligence. When
persistence is enabled, SLO writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide reliability analytics. SLO
performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  SLI[SLI/telemetry API - Azure Monitor via KoreNet] -->|read snapshot| SLO[omega20-slo-intelligence]
  SLO -->|signed report| PG[(PostgreSQL slo.slo_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.slo_reports]
  Lakehouse --> Silver[silver.slo_error_budgets / silver.slo_burn_rates]
  Silver --> Gold[gold.reliability_posture]
  Gold --> PBI[Power BI: Platform Reliability & Error Budgets]
  SLO -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.slo_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.slo_reports` | Raw `slo.slo_report` rows (JSONB report + LICK signature). |
| Silver | `silver.slo_error_budgets` | Flattened error-budget status (SLO, objective, consumed/remaining, compliant). |
| Silver | `silver.slo_burn_rates` | Flattened burn rates (SLO, window, burn rate, severity). |
| Gold | `gold.reliability_posture` | Rolling compliance %, budget-burn trend, freeze frequency, MTBF proxy per service. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); SLO never writes Fabric directly.
- Ratios are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; SLO identifiers are opaque service/SLO names.
