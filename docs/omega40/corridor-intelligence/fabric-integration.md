# CORRIDOR ↔ Microsoft Fabric Integration

Corridor Performance Intelligence is **read-only / propose-only**. It reads
payment-corridor performance metrics and produces LICK-signed corridor
intelligence. When persistence is enabled, CORRIDOR writes its own signed reports
to PostgreSQL, which mirrors into Microsoft Fabric for platform-wide corridor
analytics. CORRIDOR performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Metrics[Corridor Metrics API - KoreNet payment telemetry] -->|read snapshot| CORRIDOR[omega40-corridor-intelligence]
  CORRIDOR -->|signed report| PG[(PostgreSQL corridor.corridor_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.corridor_reports]
  Lakehouse --> Silver[silver.corridor_scores / silver.corridor_routes]
  Silver --> Gold[gold.corridor_posture]
  Gold --> PBI[Power BI: Platform Corridor Performance]
  CORRIDOR -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.corridor_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.corridor_reports` | Raw `corridor.corridor_report` rows (JSONB report + LICK signature). |
| Silver | `silver.corridor_scores` | Flattened per-corridor score (status, success rate, p50/p95/p99, latency breach, tail ratio, cost ratio, FX spread bps, composite score). |
| Silver | `silver.corridor_routes` | Flattened routing recommendations (route key, candidates, preferred corridor/rail/status/score, reroute advised). |
| Gold | `gold.corridor_posture` | Rolling success-rate trend per route, p95-vs-target headroom, cost/spread competitiveness, reroute-advisory frequency, failing/degraded corridor counts. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); CORRIDOR never writes Fabric directly.
- Success rates, scores, cost ratios, FX spread bps and tail ratios are exact
  decimal end-to-end — no float drift in the pipeline.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII; CORRIDOR identifiers are opaque corridor ids and route keys
  (source->destination:currencyPair).
