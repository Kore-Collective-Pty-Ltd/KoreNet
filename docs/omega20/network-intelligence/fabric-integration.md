# NET <-> Microsoft Fabric Integration

Network Path Intelligence is **read-only / propose-only**. It reads a network
snapshot (paths + NSG rules + routes) and produces LICK-signed network
intelligence. When persistence is enabled, NET writes its own signed reports to
PostgreSQL, which mirrors into Microsoft Fabric for platform-wide network-path
analytics. NET performs no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Topology[Topology / Metrics API - Azure Monitor / KoreNet] -->|read snapshot| NET[omega20-network-intelligence]
  NET -->|signed report| PG[(PostgreSQL network.network_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.network_reports]
  Lakehouse --> Silver[silver.net_paths / silver.net_drift]
  Silver --> Gold[gold.network_posture]
  Gold --> PBI[Power BI: Platform Network Path Posture]
  NET -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.network_events]
```

## Postgres source of truth

The `network` schema holds one append-only audit table,
`network.network_report`:

| Column | Type | Notes |
|---|---|---|
| `correlation_id` | `UUID` | Primary key; idempotent insert (`ON CONFLICT DO NOTHING`). |
| `generated_at` | `TIMESTAMPTZ` | Report time (indexed `DESC`). |
| `path_count` | `INTEGER` | Paths in the snapshot. |
| `all_paths_healthy` | `BOOLEAN` | True only when no path FAILs and there is no NSG/route drift. |
| `failing_count` | `INTEGER` | Count of `FAIL` paths. |
| `proposal_count` | `INTEGER` | PROPOSE-ONLY runbook proposals. |
| `report` | `JSONB` | Full `NetworkReport` (paths, `nsgDrift`, `routeDrift`, proposals). |
| `lick_signature` | `JSONB` | LICK HMAC-SHA256 envelope. |

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.network_reports` | Raw `network.network_report` rows (JSONB report + LICK signature). |
| Silver | `silver.net_paths` | Flattened path status (source, dest, port, status, `blockedRequired`, `egressExposed`, `unexpectedAllow`, `latencyBreach`, P95/SLA ms). |
| Silver | `silver.net_drift` | Flattened `nsgDrift` / `routeDrift` entries (rule/route name, baseline->current). |
| Gold | `gold.network_posture` | Reachability-gap rate, egress-exposure count, NSG/route drift frequency, latency-SLA breach rate. |

## Event mirroring

`net.report` notifications published to the `sentinel-events` topic flow through
a Fabric Eventstream into the Eventhouse table `kql.network_events`, giving
real-time network-posture telemetry alongside the batch medallion tables. Errors
land on `korenet-infrastructure-errors`.

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); NET never writes Fabric directly.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- Latency is integer milliseconds and reachability/drift decisions are boolean —
  no float drift is introduced in the pipeline.
- No PII; NET identifiers are opaque path descriptors, NSG rule names, and route
  next-hop names.