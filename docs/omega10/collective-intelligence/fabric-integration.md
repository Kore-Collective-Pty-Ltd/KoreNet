# CCI ↔ Microsoft Fabric Integration

The Cross-Agent Collective Intelligence service is **read-only / propose-only**.
It reads fleet cognition and produces LICK-signed collective intelligence. When
persistence is enabled, CCI writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide analytics. CCI itself performs
no Fabric writes to operational state.

## Data flow

```mermaid
flowchart LR
  Fleet[Fleet Cognition API] -->|read snapshot| CCI[omega10-collective-intelligence]
  CCI -->|signed report| PG[(PostgreSQL cci.collective_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.cci_reports]
  Lakehouse --> Silver[silver.cci_consensus]
  Silver --> Gold[gold.fleet_decision_quality]
  Gold --> PBI[Power BI: Fleet Decision Quality]
  CCI -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.cci_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.cci_reports` | Raw `cci.collective_report` rows (JSONB report + LICK signature). |
| Silver | `silver.cci_consensus` | Flattened per-proposal consensus (topic, winningOption, consensusStrength, quorum, decisive). |
| Silver | `silver.cci_routes` | Flattened capability routes (capability, topAgentId, score). |
| Gold | `gold.fleet_decision_quality` | Rolling decision-quality metrics: decisive-rate, mean confidence, escalation-rate per topic/day. |

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); CCI never writes Fabric directly.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).
- No PII: agent identifiers are opaque fleet IDs, not personal data.
