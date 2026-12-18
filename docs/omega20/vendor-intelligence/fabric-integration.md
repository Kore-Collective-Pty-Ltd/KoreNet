# VEN ↔ Microsoft Fabric Integration

Licensing & Vendor Spend Intelligence (Omega 20 #26) is **read-only /
propose-only**. It reads a vendor-spend snapshot (supplied in the request body
or pulled from the upstream spend API) and produces a LICK-signed
`VendorSpendReport`. When persistence is enabled, VEN writes its own signed
reports to PostgreSQL, which mirrors into Microsoft Fabric for platform-wide
vendor-spend analytics. VEN performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Spend[Spend API - license/seat data via KoreNet] -->|read snapshot| VEN[omega20-vendor-intelligence]
  Body[POST /api/v1/vendor/analyze - spend snapshot] -->|analyze| VEN
  VEN -->|signed report| PG[(PostgreSQL vendorspend.spend_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.ven_reports]
  Lakehouse --> Silver[silver.ven_licenses / silver.ven_dimensions]
  Silver --> Gold[gold.vendorspend_posture]
  Gold --> PBI[Power BI: Platform Vendor Spend]
  VEN -->|sentinel-events / ven.report| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.ven_events]
```

## Postgres system of record

The signed report is persisted append-only to `vendorspend.spend_report`
(`CREATE SCHEMA IF NOT EXISTS vendorspend`), keyed on `correlation_id` (UUID
primary key — one row per analysis run):

| Column | Type | Contents |
|---|---|---|
| `correlation_id` | `UUID` (PK) | Correlation id of the analysis run. |
| `generated_at` | `timestamptz` | `VendorSpendReport.generatedAt`. |
| `license_count` | `int` | Licenses in the analyzed snapshot. |
| `all_licenses_healthy` | `bool` | Whether every license scored `HEALTHY`. |
| `failing_count` | `int` | Licenses with status `FAILING`. |
| `proposal_count` | `int` | Number of PROPOSE-ONLY runbook proposals. |
| `report` | `JSONB` | Full report (by-alias): per-license dimensions + proposals. |
| `lick_signature` | `JSONB` | LICK HMAC-SHA256 signature block. |

Indexes: `ix_vendorspend_report_generated_at` (recency) and a GIN
`ix_vendorspend_report_jsonb` (`report jsonb_path_ops`) for containment queries.
The `vendorspend.at_risk` view surfaces failing / degraded runs.

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.ven_reports` | Raw `vendorspend.spend_report` rows (JSONB report + LICK signature). |
| Silver | `silver.ven_licenses` | Flattened per-license status (license score, renewal/utilisation/rightsizing/spend/contract status). |
| Silver | `silver.ven_dimensions` | Flattened dimension results + contract-risk (missing-required / tier-change / locked-waste / added). |
| Gold | `gold.vendorspend_posture` | Rolling failing-license trend, wasted-spend distribution, renewal-window exposure, rightsize/reconcile proposal rate. |

## Event surface

VEN emits the `ven.report` event to the `sentinel-events` topic
(`VEN_EVENT_TOPIC`) on every analysis, and routes errors to
`korenet-infrastructure-errors` (`VEN_ERROR_TOPIC`). Every message carries
`correlationId`, `severity`, and `source` (always
`omega20-vendor-intelligence`); events are emitted only when
`SERVICE_BUS_NAMESPACE_FQDN` is configured, otherwise logged to stdout
(`NO_SILENT_FAILURES`). The Event Grid contract publishes the CloudEvents
`KoreNet.VendorSpend.ReportProduced`, `KoreNet.VendorSpend.LicenseFailing`,
`KoreNet.VendorSpend.ContractRiskDetected`,
`KoreNet.VendorSpend.SpendWasteOverCeiling` and
`KoreNet.VendorSpend.RenewalReviewProposed`.

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); VEN never writes Fabric directly.
- Scores, ratios and money are exact `NUMERIC` / `Decimal` end-to-end — no float
  drift through the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; VEN identifiers are opaque vendor / license / entitlement names, and
  only aggregate license statistics are stored.
