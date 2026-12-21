# OBS ↔ Microsoft Fabric Integration

Observability Coverage Intelligence (OBS) is **read-only / propose-only**. It reads
an observability inventory and produces LICK-signed coverage intelligence. When
persistence is enabled, OBS writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide observability-coverage analytics.
OBS performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  INV[Observability inventory API - KoreNet] -->|read snapshot| OBS[omega20-obs-coverage-intelligence]
  OBS -->|signed report| PG[(PostgreSQL obscoverage.coverage_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.obs_reports]
  Lakehouse --> Silver[silver.obs_entity_coverage / silver.obs_gaps]
  Silver --> Gold[gold.observability_posture]
  Gold --> PBI[Power BI: Platform Observability Coverage]
  OBS -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.obs_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.obs_reports` | Raw `obscoverage.coverage_report` rows (JSONB report + LICK signature). |
| Silver | `silver.obs_entity_coverage` | Flattened per-entity coverage (entity, tier, coverageScore, pillarsPresent, status, sloLinked). |
| Silver | `silver.obs_gaps` | Flattened gaps (entity, gapType, pillar, severity). |
| Gold | `gold.observability_posture` | Rolling all-entities-covered %, gap-severity trend, blindspot count, per-pillar coverage rate per service. |

## Fabric-gated mutation posture

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); OBS never writes Fabric directly.
- Coverage scores are exact `Decimal` end-to-end — serialized as decimal strings,
  no float drift in the pipeline.
- Reports carry a LICK signature (`keyId` `obs-lick-primary`); the mirroring job
  verifies it before promoting a row from bronze to silver (anti-tamper).
- No PII; OBS identifiers are opaque service/entity names plus boolean
  signal-presence flags.

## Governance

- Bronze retains the immutable append-only report ledger keyed by `correlation_id`.
- Silver/gold are derived, recomputable projections; the signed bronze row is the
  source of truth.
- Event topics (`sentinel-events` → `korenet-obs-consumer`;
  `korenet-infrastructure-errors`) feed the Fabric Eventhouse for near-real-time
  coverage-drift and error monitoring.
