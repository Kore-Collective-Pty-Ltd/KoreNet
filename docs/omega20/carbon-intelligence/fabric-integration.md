# CARB ↔ Microsoft Fabric Integration

Carbon / Sustainability Intelligence is **read-only / propose-only**. It reads
workload utilisation and regional grid-intensity data and produces LICK-signed
carbon intelligence. When persistence is enabled, CARB writes its own signed
reports to PostgreSQL, which mirrors into Microsoft Fabric for platform-wide
sustainability analytics. CARB performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Telemetry[Metrics + grid-intensity API via KoreNet] -->|read snapshot| CARB[omega20-carbon-intelligence]
  CARB -->|signed report| PG[(PostgreSQL carbon.carbon_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.carbon_reports]
  Lakehouse --> Silver[silver.carb_footprints / silver.carb_recommendations]
  Silver --> Gold[gold.sustainability_posture]
  Gold --> PBI[Power BI: Platform Carbon & Sustainability]
  CARB -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.carbon_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.carbon_reports` | Raw `carbon.carbon_report` rows (JSONB report + LICK signature). |
| Silver | `silver.carb_footprints` | Flattened per-workload footprints (energy, kgCO2e, region, severity). |
| Silver | `silver.carb_recommendations` | Flattened relocation recommendations (from/to region, saving). |
| Gold | `gold.sustainability_posture` | Rolling total kgCO2e, kWh, realised vs potential savings, renewable-mix trend. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); CARB never writes Fabric directly.
- Emissions are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; CARB identifiers are opaque workload/namespace/region names.
