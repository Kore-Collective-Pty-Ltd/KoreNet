# SANC ↔ Microsoft Fabric Integration

Sanctions & Watchlist Screening Intelligence is **read-only / propose-only**. It
reads a screening snapshot (parties + watchlist entries) and produces LICK-signed
screening intelligence. When persistence is enabled, SANC writes its own signed
reports to PostgreSQL, which mirrors into Microsoft Fabric for platform-wide
sanctions analytics. SANC performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Source[Screening source - watchlists + parties via KoreNet] -->|read snapshot| SANC[omega30-sanctions-intelligence]
  SANC -->|signed report| PG[(PostgreSQL sanc.sanc_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.sanc_reports]
  Lakehouse --> Silver[silver.sanc_parties / silver.sanc_matches]
  Silver --> Gold[gold.sanc_posture]
  Gold --> PBI[Power BI: Platform Sanctions & Watchlist Screening]
  SANC -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.sanc_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.sanc_reports` | Raw `sanc.sanc_report` rows (JSONB report + LICK signature). |
| Silver | `silver.sanc_parties` | Flattened per-party results (party identifier, status, best score, match count). |
| Silver | `silver.sanc_matches` | Flattened per-match rows (watchlist entry id, source, match score, match class). |
| Gold | `gold.sanc_posture` | Rolling HIT/REVIEW rate, high-severity-list (OFAC/UN) hit frequency, false-positive ratio, screening throughput. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); SANC never writes Fabric directly.
- Match scores are exact `NUMERIC`/Decimal end-to-end — no float drift in the
  pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII: only party identifiers, match scores, and public watchlist labels are
  stored or mirrored — raw party names are never persisted.
