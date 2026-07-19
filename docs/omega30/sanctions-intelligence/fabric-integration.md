# SANC ↔ Microsoft Fabric Integration

Sanctions & Watchlist Screening Intelligence is **read-only / propose-only**. It
reads screening batches and produces LICK-signed screening reports. When
persistence is enabled, SANC writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide compliance analytics. SANC
performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Upstream[Watchlist API - subjects + entries via KoreNet] -->|read batch| SANC[omega30-sanctions-intelligence]
  SANC -->|signed report| PG[(PostgreSQL sanc.screening_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.sanc_reports]
  Lakehouse --> Silver[silver.sanc_subjects / silver.sanc_matches]
  Silver --> Gold[gold.sanc_posture]
  Gold --> PBI[Power BI: Platform Sanctions Screening]
  SANC -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.sanc_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.sanc_reports` | Raw `sanc.screening_report` rows (JSONB report + LICK signature). |
| Silver | `silver.sanc_subjects` | Flattened per-subject screens (status, top score, match/disambiguated counts). |
| Silver | `silver.sanc_matches` | Flattened match candidates (list source, tier, score, active flag, disambiguation reason). |
| Gold | `gold.sanc_posture` | Rolling hit rate, review-band rate, false-positive rate, stale-list frequency, match-tier mix. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); SANC never writes Fabric directly.
- Scores are exact `NUMERIC`/Decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- Screening data is compliance metadata; the pipeline surfaces no downstream
  operational identifiers.
