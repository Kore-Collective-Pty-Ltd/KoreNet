# AEI ↔ Microsoft Fabric Integration

Access & Entitlement Intelligence is **read-only / propose-only**. It reads an
IAM access snapshot and produces LICK-signed access intelligence. When
persistence is enabled, AEI writes its own signed reports to PostgreSQL, which
mirrors into Microsoft Fabric for platform-wide access analytics. AEI performs no
Fabric writes to operational state, and it never mutates any identity, role or
permission.

## Data flow

```mermaid
flowchart LR
  IAM[IAM API - identities, roles, granted/used permissions, MFA state] -->|read snapshot| AEI[omega20-access-intelligence]
  AEI -->|signed report| PG[(PostgreSQL access.access_report)]
  PG -->|Fabric mirroring / CDC| Lakehouse[Fabric Lakehouse: bronze.access_reports]
  Lakehouse --> Silver[silver.aei_identities / silver.aei_drift]
  Silver --> Gold[gold.access_posture]
  Gold --> PBI[Power BI: Access & Entitlement Intelligence]
  AEI -->|sentinel-events| Bus[(Service Bus)]
  Bus -->|Eventstream| EH[Fabric Eventhouse: kql.access_events]
```

## Medallion layers

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.access_reports` | Raw `access.access_report` rows (JSONB report + LICK signature). |
| Silver | `silver.aei_identities` | Flattened per-identity risk (status, riskScore, unusedRatio, overPrivileged, dormant, daysInactive, mfaGap). |
| Silver | `silver.aei_drift` | Flattened RBAC drift (extraRoles / missingRoles per identity). |
| Gold | `gold.access_posture` | Rolling over-privilege rate, dormant-identity count, MFA-gap count, and least-privilege trend. |

## Postgres source schema

AEI's persistence is the append-only `access.access_report` table (schema
`access`), keyed by `correlationId`, storing `identity_count`,
`all_identities_healthy`, `failing_count`, `proposal_count`, the full report
JSONB and its LICK signature. The `access.at_risk` view exposes reports with at
least one failing identity. This table is the bronze source for the Fabric mirror.

## Fabric-gated mutation posture

- All Fabric writes flow through the KoreNet Fabric proxy (`fabric_confirmRoute`
  / `fabric_execute`); AEI never writes Fabric directly.
- The mirror is one-directional: `access.access_report` → bronze. Fabric never
  writes back into AEI or into any identity/role/permission store.
- Reports carry a LICK signature; the mirroring job verifies it before promoting
  a row from bronze to silver (anti-tamper).

## Event topics

- Reports publish `aei.report` to `sentinel-events`
  (subscription `korenet-aei-consumer`), feeding the Fabric Eventhouse via
  Eventstream.
- Errors route to `korenet-infrastructure-errors` (`NO_SILENT_FAILURES`).

## Governance

- Unused-permission ratios and risk scores are exact `NUMERIC`/Decimal
  end-to-end — no float drift in the pipeline.
- Identity/permission data is confidential entitlement metadata; no credentials,
  secrets or payment data enter the pipeline.
- Every mirrored row carries its `correlationId` for end-to-end lineage.
