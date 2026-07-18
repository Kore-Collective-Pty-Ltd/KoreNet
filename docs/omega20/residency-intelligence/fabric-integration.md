# RES ↔ Microsoft Fabric Integration

Data Residency & Sovereignty Intelligence is **read-only / propose-only**. It
reads a data-asset snapshot and produces LICK-signed sovereignty intelligence.
When persistence is enabled, RES writes its own signed reports to PostgreSQL,
which mirrors into Microsoft Fabric for platform-wide residency analytics. RES
performs no Fabric writes to operational state, and it never migrates data,
blocks a flow, attaches a policy, or pins a region.

## Data flow

```mermaid
flowchart LR
  Catalog[Data catalog - asset region-of-record / actual / allowed regions via KoreNet] -->|read snapshot| RES[omega20-residency-intelligence]
  RES -->|signed report| PG[(PostgreSQL residency.residency_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.residency_reports]
  Lakehouse --> Silver[silver.res_assets / silver.res_violations]
  Silver --> Gold[gold.residency_posture]
  Gold --> PBI[Power BI: Data Residency & Sovereignty]
  RES -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.residency_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.residency_reports` | Raw `residency.residency_report` rows (JSONB report + LICK signature). |
| Silver | `silver.res_assets` | Flattened per-asset residency (namespace/name, classification, sovereigntyScore, status, regionOfRecord, requiresResidency, policyPresent). |
| Silver | `silver.res_violations` | Flattened hard breaches (outOfBoundaryRegions, crossBorderRegions, regionOfRecordViolation, policyGap) with the proposed runbook id. |
| Gold | `gold.residency_posture` | Rolling compliant-asset ratio, violation trend, cross-border-flow frequency, and policy-coverage gap over time. |

## Source schema

RES persists only its own signed outputs; it reads asset residency upstream and
never stores the regulated payload.

| Column | Type | Meaning |
|---|---|---|
| `correlation_id` | `UUID` (PK) | Report correlationId. |
| `generated_at` | `TIMESTAMPTZ` | Report generation time. |
| `asset_count` | `INTEGER` | Assets scored. |
| `all_assets_compliant` | `BOOLEAN` | True only when every asset is COMPLIANT. |
| `violation_count` | `INTEGER` | Assets whose status is VIOLATION. |
| `proposal_count` | `INTEGER` | Propose-only runbooks emitted. |
| `report` | `JSONB` | Full `ResidencyReport` (per-asset dimensions + proposals). |
| `lick_signature` | `JSONB` | LICK HMAC-SHA256 signature envelope. |

The view `residency.non_compliant` selects reports where
`all_assets_compliant = false` for direct Fabric bronze pickup.

## Event topics

- Domain events → `sentinel-events` (subscription `korenet-res-consumer`):
  `res.service.started`, `res.report.generated`. A report with any violation
  raises `res.report.generated` severity to `MEDIUM`.
- Errors → `korenet-infrastructure-errors` (every caught error, with
  correlationId + severity).
- Eventstream fans these into the Fabric Eventhouse for KQL residency analytics.

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); RES never writes Fabric directly. Any residency mutation
  (migrate / block / attach / pin) is a gated runbook, not a Fabric write.
- Sovereignty scores are exact `NUMERIC`/Decimal end-to-end — no float drift in
  the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; RES identifiers are opaque namespace/asset names, region codes, and
  classification labels — never the regulated data itself.