# Resilience — Cost/Capacity (§45), DR Reconstruction (§42), Blue/Green (§43)

Spec-to-code map for the resilience feature of `UniversalOnboarding.Module`.

## Cost / Capacity model (§45)

`Engines/CostCapacityEngine.cs` — pure, deterministic classification over a
`DesiredStateManifest`. `Compute(dsm, kind?)` returns `CostCapacityReport`:

- `mssqlTier` — S0 → GP_Gen5 → BC_Gen5 → HS_Gen5 → P-series ladder driven by
  `databases.topology`, module count and dedicated isolation count.
- `drClass` — `none` | `zone` | `geo` from jurisdiction + sovereignty
  (dedicated topology or sovereign kind ⇒ `geo`).
- `costClass` — `LOW` | `MEDIUM` | `HIGH` | `SOVEREIGN`
  (`dedicated*3 + dbCount + moduleCount` score; dedicated topology or sovereign
  kind — COUNTRY/KINGDOM/REGULATOR/KORENATION_ENTITY — forces `SOVEREIGN`).
- `capacityClass` — `SMALL` | `MEDIUM` | `LARGE` | `SOVEREIGN`
  (module + Service Bus artefact count).
- `growthModel` — deterministic `expectedUsersFactor` / `expectedTxnFactor`
  multipliers from module count, financial capabilities and isolation.
- Also emits `computeClass`, `storageGbEstimate`, `backupClass`,
  `serviceBusTier`, `networkingClass`, `monitoringClass`, `supportClass` and
  `estimatedMonthlyClass`.

## Deployment strategy (§43)

`CostCapacityEngine.DeploymentStrategy(dsm, kind?)` → `{strategy, reason,
switchCriteria[]}`. `blue_green` is mandatory when the topology is `dedicated`,
the onboarding kind is `BANK|COUNTRY|KINGDOM|REGULATOR`, or settlement/treasury
capabilities are present; otherwise `rolling`.

## DR reconstruction bundle (§42)

`Services/ResilienceService.ReconstructionBundleAsync(onboardingId)` builds:

- `latestApprovedDsm` — id, version, hash and full manifest of the newest DSM in
  an approved-or-later state (fails closed when none exists).
- `mssqlBackups` — per-database `{database, pitrRetentionDays, geoRedundant:true}`
  derived from `databases.resources` (dedicated ⇒ 35-day PITR).
- `secretReferences` — Key Vault / Workload Identity **references only**
  (`kv://korenet-secrets/{name}`); secret material is never emitted.
- `iacReferences` — `terraform/korenet`, `bicep/korenet`.
- `configuration` — template, capabilities, module keys.
- `plan` — latest provisioning plan JSON (nullable).
- `generatedAt` — generation timestamp.

Generation is audited as `ReconstructionBundleGenerated` via the AuditFabric.

## DR test evidence (§42)

`Entities/ResilienceEntities.cs` — `DrTestRecordEntity` (`dsm.dr_test_records`:
record_id, onboarding_id, dsm_id, result `pass|fail`, evidence_ref, tested_by,
tested_at, rowversion) registered through `DrTestRecordConfiguration`
(`IEntityTypeConfiguration<T>` — no DbContext edits). DDL in
`sql/031_resilience.sql`. Records are audited as `DrTestRecorded`.

## API surface

`Controllers/ResilienceController.cs`:

| Route | Purpose |
|---|---|
| `GET api/dsm/{dsmId}/cost-capacity` | §45 report |
| `GET api/dsm/{dsmId}/deployment-strategy` | §43 strategy |
| `GET api/onboarding/{id}/reconstruction-bundle` | §42 bundle |
| `POST api/onboarding/{id}/dr-test` `{result,evidenceRef}` | record DR test |
| `GET api/onboarding/{id}/dr-tests` | DR test history |

Tests: `UniversalOnboarding.Module.Tests/ResilienceTests.cs` (xUnit +
FluentAssertions + EF InMemory; production store remains MSSQL).
