# REL ↔ Microsoft Fabric Integration

Release Train Intelligence (Omega 20 #20) is **read-only / propose-only**. It
reads a release-train snapshot (supplied in the request body or pulled from the
upstream metrics API) and produces a LICK-signed `ReleaseTrainReport`. When
persistence is enabled, REL writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide release-readiness analytics. REL
performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Metrics API - release stats via KoreNet] -->|read snapshot| REL[omega20-release-intelligence]
  Body[POST /api/v1/releasetrain/analyze - train snapshot] -->|analyze| REL
  REL -->|signed report| PG[(PostgreSQL release.train_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.rel_reports]
  Lakehouse --> Silver[silver.rel_services / silver.rel_dimensions]
  Silver --> Gold[gold.releasetrain_posture]
  Gold --> PBI[Power BI: Platform Release Readiness]
  REL -->|sentinel-events / rel.report| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.rel_events]
```

## Postgres system of record

The signed report is persisted append-only to `release.train_report`
(`CREATE SCHEMA IF NOT EXISTS release`), keyed on `correlation_id` (UUID primary
key — one row per analysis run):

| Column | Type | Contents |
|---|---|---|
| `correlation_id` | `UUID` (PK) | Correlation id of the analysis run. |
| `generated_at` | `timestamptz` | `ReleaseTrainReport.generatedAt`. |
| `train` | `text` | Name of the analyzed release train. |
| `service_count` | `int` | Services in the analyzed train. |
| `all_services_ready` | `bool` | Whether every service scored `READY`. |
| `blocked_count` | `int` | Services with status `BLOCKED`. |
| `collision_count` | `int` | Change collisions detected on shared interfaces. |
| `proposal_count` | `int` | Number of PROPOSE-ONLY runbook proposals. |
| `report` | `JSONB` | Full report (by-alias): per-service dimensions + collisions + proposals. |
| `lick_signature` | `JSONB` | LICK HMAC-SHA256 signature block. |

Indexes: `ix_release_train_report_generated_at` (recency) and a GIN
`ix_release_train_report_jsonb` (`report jsonb_path_ops`) for containment
queries. The `release.at_risk` view surfaces blocked / colliding runs.

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.rel_reports` | Raw `release.train_report` rows (JSONB report + LICK signature). |
| Silver | `silver.rel_services` | Flattened per-service status (readiness score, tests/dependencies/freeze/blockers/approvals status). |
| Silver | `silver.rel_dimensions` | Flattened dimension results + change collisions (interface, colliding services, severity). |
| Gold | `gold.releasetrain_posture` | Rolling blocked-service trend, change-collision frequency, freeze-window distribution, schedule/hold proposal rate. |

## Event surface

REL emits the `rel.report` event to the `sentinel-events` topic
(`REL_EVENT_TOPIC`) on every analysis, and routes errors to
`korenet-infrastructure-errors` (`REL_ERROR_TOPIC`). Every message carries
`correlationId`, `severity`, and `source` (always
`omega20-release-intelligence`); events are emitted only when
`SERVICE_BUS_NAMESPACE_FQDN` is configured, otherwise logged to stdout
(`NO_SILENT_FAILURES`). The Event Grid contract publishes the CloudEvents
`KoreNet.ReleaseTrain.ReportProduced`, `KoreNet.ReleaseTrain.ServiceBlocked`,
`KoreNet.ReleaseTrain.ChangeCollisionDetected`,
`KoreNet.ReleaseTrain.TrainScheduleProposed` and
`KoreNet.ReleaseTrain.FreezeExtensionProposed`.

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); REL never writes Fabric directly.
- Scores and ratios are exact `NUMERIC` / `Decimal` end-to-end — no float drift
  through the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; REL identifiers are opaque service / team / interface names, and only
  aggregate release signals are stored.
