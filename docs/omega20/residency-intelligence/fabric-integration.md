# RES ↔ Microsoft Fabric Integration

Data Residency & Sovereignty Intelligence is **read-only / propose-only**. It
reads an inventory snapshot (data stores + data flows + residency policies) and
produces LICK-signed residency intelligence. When persistence is enabled, RES
writes its own signed reports to PostgreSQL, which mirrors into Microsoft Fabric
for platform-wide residency analytics. RES performs no Fabric writes to
operational state.

## Data flow

```mermaid
flowchart LR
  Inv[Inventory API - data stores / flows / policies via KoreNet] -->|read snapshot| RES[omega20-residency-intelligence]
  RES -->|signed report| PG[(PostgreSQL residency.residency_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.residency_reports]
  Lakehouse --> Silver[silver.res_store_conformance / silver.res_cross_border]
  Silver --> Gold[gold.residency_posture]
  Gold --> PBI[Power BI: Data Residency & Sovereignty]
  RES -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.residency_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.residency_reports` | Raw `residency.residency_report` rows (JSONB report + LICK signature). |
| Silver | `silver.res_store_conformance` | Flattened store conformance (region/replication conformance, risk score, state). |
| Silver | `silver.res_cross_border` | Flattened cross-border flows (source/dest jurisdiction, disposition, regulated flag). |
| Gold | `gold.residency_posture` | Rolling conformance-score trend, violation frequency by jurisdiction, cross-border disallowed rate, unpoliced-dataset count. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); RES never writes Fabric directly.
- Scores are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No dataset payloads leave RES; identifiers are opaque store/flow/dataset names
  plus region and jurisdiction codes.
