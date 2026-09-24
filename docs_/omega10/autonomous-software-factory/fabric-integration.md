# ASF ↔ Microsoft Fabric Integration

The Autonomous Software Factory is **read-only / propose-only**. It reads
delivery-pipeline data and produces LICK-signed delivery intelligence. When
persistence is enabled, ASF writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide engineering analytics. ASF
itself performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  GH[Delivery API / GitHub] -->|read snapshot| ASF[omega10-autonomous-software-factory]
  ASF -->|signed report| PG[(PostgreSQL asf.factory_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.asf_reports]
  Lakehouse --> Silver[silver.asf_dora]
  Silver --> Gold[gold.delivery_performance]
  Gold --> PBI[Power BI: Engineering Delivery Performance]
  ASF -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.asf_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.asf_reports` | Raw `asf.factory_report` rows (JSONB report + LICK signature). |
| Silver | `silver.asf_dora` | Flattened DORA metrics per report (frequency, lead time, CFR, MTTR, bands). |
| Silver | `silver.asf_pipelines` | Flattened pipeline health (name, success/failure rate, status). |
| Gold | `gold.delivery_performance` | Rolling DORA trend, deployment-frequency and change-failure-rate over time, flaky-test burn-down. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); ASF never writes Fabric directly.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII: PR authors are opaque handles used only for routing/attribution
  analytics, never personal data enrichment.
