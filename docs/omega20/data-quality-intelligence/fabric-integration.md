# DQ ↔ Microsoft Fabric Integration

Data Quality Intelligence (Omega 20 #14) is **read-only / propose-only**. It
reads a dataset-quality snapshot (supplied in the request body or pulled from the
upstream metrics API) and produces a LICK-signed `DataQualityReport`. When
persistence is enabled, DQ writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide data-quality analytics. DQ
performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - dataset stats via KoreNet] -->|read snapshot| DQ[omega20-data-quality-intelligence]
  Body[POST /api/v1/dataquality/analyze - dataset snapshot] -->|analyze| DQ
  DQ -->|signed report| PG[(PostgreSQL dataquality.quality_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.dq_reports]
  Lakehouse --> Silver[silver.dq_datasets / silver.dq_dimensions]
  Silver --> Gold[gold.dataquality_posture]
  Gold --> PBI[Power BI: Platform Data Quality]
  DQ -->|sentinel-events / dq.report| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.dq_events]
```

## Postgres system of record

The signed report is persisted append-only to `dataquality.quality_report`
(`CREATE SCHEMA IF NOT EXISTS dataquality`), keyed on `correlation_id` (UUID
primary key — one row per analysis run):

| Column | Type | Contents |
|---|---|---|
| `correlation_id` | `UUID` (PK) | Correlation id of the analysis run. |
| `generated_at` | `timestamptz` | `DataQualityReport.generatedAt`. |
| `dataset_count` | `int` | Datasets in the analyzed snapshot. |
| `all_datasets_healthy` | `bool` | Whether every dataset scored `HEALTHY`. |
| `failing_count` | `int` | Datasets with status `FAILING`. |
| `proposal_count` | `int` | Number of PROPOSE-ONLY runbook proposals. |
| `report` | `JSONB` | Full report (by-alias): per-dataset dimensions + proposals. |
| `lick_signature` | `JSONB` | LICK HMAC-SHA256 signature block. |

Indexes: `ix_dataquality_report_generated_at` (recency) and a GIN
`ix_dataquality_report_jsonb` (`report jsonb_path_ops`) for containment queries.
The `dataquality.at_risk` view surfaces failing / degraded runs.

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.dq_reports` | Raw `dataquality.quality_report` rows (JSONB report + LICK signature). |
| Silver | `silver.dq_datasets` | Flattened per-dataset status (quality score, freshness/completeness/volume/dedupe/schema status). |
| Silver | `silver.dq_dimensions` | Flattened dimension results + schema-drift (added / removed-required / type-changed). |
| Gold | `gold.dataquality_posture` | Rolling failing-dataset trend, schema-drift frequency, duplicate-ratio distribution, backfill/quarantine proposal rate. |

## Event surface

DQ emits the `dq.report` event to the `sentinel-events` topic
(`DQ_EVENT_TOPIC`) on every analysis, and routes errors to
`korenet-infrastructure-errors` (`DQ_ERROR_TOPIC`). Every message carries
`correlationId`, `severity`, and `source` (always
`omega20-data-quality-intelligence`); events are emitted only when
`SERVICE_BUS_NAMESPACE_FQDN` is configured, otherwise logged to stdout
(`NO_SILENT_FAILURES`). The Event Grid contract publishes the CloudEvents
`KoreNet.DataQuality.ReportProduced`, `KoreNet.DataQuality.DatasetFailing`,
`KoreNet.DataQuality.SchemaDriftDetected`,
`KoreNet.DataQuality.DuplicatesOverCeiling` and
`KoreNet.DataQuality.BackfillProposed`.

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); DQ never writes Fabric directly.
- Scores and ratios are exact `NUMERIC` / `Decimal` end-to-end — no float drift
  through the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; DQ identifiers are opaque namespace / dataset / column names, and only
  aggregate column statistics are stored.
