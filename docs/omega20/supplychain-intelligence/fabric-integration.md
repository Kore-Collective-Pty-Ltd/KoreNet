# SCI ↔ Microsoft Fabric Integration

Dependency & Supply-Chain Intelligence (SCI) is **read-only / propose-only**. It
reads a supply-chain snapshot (components + SBOM baseline) and produces
LICK-signed supply-chain intelligence. When persistence is enabled, SCI writes
its own signed reports to PostgreSQL, which mirrors into Microsoft Fabric for
platform-wide supply-chain analytics. SCI performs no Fabric writes to
operational state.

## Data flow

```mermaid
flowchart LR
  Scan[Scan / SBOM source - components + baseline via KoreNet] -->|read snapshot| SCI[omega20-supplychain-intelligence]
  SCI -->|LICK-signed report| PG[(PostgreSQL supplychain.supplychain_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.supplychain_reports]
  Lakehouse --> Silver[silver.sci_components / silver.sci_sbom_diff]
  Silver --> Gold[gold.supplychain_posture]
  Gold --> PBI[Power BI: Platform Supply-Chain Risk]
  SCI -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.supplychain_events]
```

## Persistence schema (source of the mirror)

SCI's only write target is the append-only audit sink
`supplychain.supplychain_report` (idempotent DDL applied at startup):

| Column | Type | Meaning |
|---|---|---|
| `correlation_id` | `UUID` (PK) | Report correlationId. |
| `generated_at` | `TIMESTAMPTZ` | Report timestamp. |
| `component_count` | `INTEGER` | Components assessed. |
| `all_components_healthy` | `BOOLEAN` | True only when every component is `OK`. |
| `failing_count` | `INTEGER` | Components with status `FAIL`. |
| `proposal_count` | `INTEGER` | Propose-only runbook proposals emitted. |
| `report` | `JSONB` | Full `SupplyChainReport` (components, `sbomDiff`, proposals) by camelCase alias. |
| `lick_signature` | `JSONB` | HMAC-SHA256 LICK envelope over the canonical report payload. |

The `supplychain.at_risk` view surfaces reports where `all_components_healthy =
false`. When `KORENET_PG_CONNECTION_STRING` is unset the store is a no-op and SCI
still runs as a pure analyzer.

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.supplychain_reports` | Raw `supplychain.supplychain_report` rows (JSONB report + LICK signature). |
| Silver | `silver.sci_components` | Flattened per-component risk (status, riskScore, critical/high/medium/low counts, KEV, licenseStatus, attested, fixable). |
| Silver | `silver.sci_sbom_diff` | Flattened SBOM diff (added / removed / versionChanged). |
| Gold | `gold.supplychain_posture` | Rolling failing-component rate, KEV exposure trend, denied-license count, unattested-component count, and remediation-proposal frequency. |

## Event stream into Fabric

SCI emits the authoritative `sci.report` event to the `sentinel-events` topic
(subscription `korenet-sci-consumer`); errors route to
`korenet-infrastructure-errors`. Expressed as CloudEvents 1.0 for Fabric
Eventstream ingestion, the notification/insight events are
`KoreNet.SupplyChain.ReportProduced`, `KoreNet.SupplyChain.ComponentFailed`,
`KoreNet.SupplyChain.SbomChanged`, and `KoreNet.SupplyChain.RemediationProposed`.
SCI emits notification/insight events only — never an execution command.

## Governance

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); SCI never writes Fabric directly.
- Risk scores are exact `NUMERIC`/`Decimal` end-to-end — no float drift in the
  pipeline; `riskScore` is carried as a decimal string.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper, `NO_SIGNATURE_NO_TRUST`).
- No PII; SCI identifiers are opaque component `name@version` strings, license
  ids, and public CVE ids.
- Runbook proposals mirrored to Fabric are advisory records only; execution
  stays out of band via the gated runbook executor with PNR preflight.
