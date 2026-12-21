# SETRISK ↔ Microsoft Fabric Integration

Settlement & Payment Risk Intelligence is **read-only / propose-only**. It reads
a settlement snapshot and produces LICK-signed risk intelligence. When
persistence is enabled, SETRISK writes its own signed reports to PostgreSQL,
which mirrors into Microsoft Fabric for platform-wide settlement-risk analytics.
SETRISK performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Settlement[Settlement API - KoreNet S.A.T.O.S.H.I / nostro book] -->|read snapshot| SETRISK[omega30-settlement-risk-intelligence]
  SETRISK -->|signed report| PG[(PostgreSQL setrisk.risk_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.setrisk_reports]
  Lakehouse --> Silver[silver.setrisk_obligations / silver.setrisk_herstatt]
  Silver --> Gold[gold.setrisk_posture]
  Gold --> PBI[Power BI: Platform Settlement & Payment Risk]
  SETRISK -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.setrisk_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.setrisk_reports` | Raw `setrisk.risk_report` rows (JSONB report + LICK signature). |
| Silver | `silver.setrisk_obligations` | Flattened per-obligation risk (status, fail bucket, CLS gap, risk factors). |
| Silver | `silver.setrisk_herstatt` | Flattened Herstatt exposure per obligation (counterparty, currency, exposure). |
| Gold | `gold.setrisk_posture` | Rolling total Herstatt exposure, CLS-gap trend, fail-forecast distribution, critical-obligation frequency. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); SETRISK never writes Fabric directly.
- Amounts/exposures are exact `NUMERIC`/Decimal end-to-end — no float drift in
  the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; SETRISK identifiers are opaque obligation references and counterparty
  short-names.
