# Bank Profile + Integration Provenance (§18, §59)

Spec-to-code map for the bank onboarding profile and integration provenance
feature in `UniversalOnboarding.Module`. MSSQL-only.

## What it captures (§18)

| Capture | Storage |
|---|---|
| Legal identity | `onboarding.bank_profiles.legal_name` |
| Licence + regulator | `licence_number`, `regulator` (both required) |
| Jurisdictions | `jurisdictions_json` (≥1 required) |
| SWIFT/BIC, LEI | `bic` (ISO 9362, 8/11 chars, required), `lei` (ISO 17442, 20 alnum, optional) |
| Clearing identifiers | `clearing_ids_json` |
| RTGS memberships | `rtgs_memberships_json` |
| Correspondents / nostro / vostro | `correspondents_json`, `nostro_accounts_json`, `vostro_accounts_json` |
| Branches | `branches_json` |
| Currencies / products | `currencies_json` (≥1 required), `products_json` |
| Treasury / ops / compliance / risk / technology contacts | `contacts_json` |

## Provenance model (§59)

Every integration gets one row in `registry.integration_provenance` keyed by
`(onboarding_id, integration_key)` carrying:

- `owner`, `hosting_location`, `endpoint`, `auth_method`, `environment`
- `provenance` — closed set: `BANK_HOSTED | KORENET_HOSTED | THIRD_PARTY_HOSTED | TEST | SIMULATED | PRODUCTION`
- `authoritative_party`, `verification_method`, `verified_at` (nullable)

**Authority is never inferred from naming** — an integration key containing
"prod" or "live" means nothing; only an attested record counts.

**Fail closed:** `provenance = PRODUCTION` without `verified_at` is rejected
in `BankProfileService.RecordProvenanceAsync` and again at the database
boundary (`CK_ip_production_verified`).

## Code map

| Artefact | File |
|---|---|
| Entities + EF configs | `UniversalOnboarding.Module/Entities/BankProfileEntities.cs` |
| Pure validation engine (BIC/LEI/profile/provenance set) | `UniversalOnboarding.Module/Engines/BankProfileEngine.cs` |
| Service (`IScopedService`, auto-registered) | `UniversalOnboarding.Module/Services/BankProfileService.cs` |
| API | `UniversalOnboarding.Module/Controllers/BankProfileController.cs` |
| SQL fragment | `UniversalOnboarding.Module/sql/029_bank_profile.sql` |
| Tests | `UniversalOnboarding.Module.Tests/BankProfileTests.cs` |

## API

| Method | Route | Purpose |
|---|---|---|
| PUT | `api/onboarding/bank/{id}/profile` | Upsert bank profile (validates BIC/LEI + required fields) |
| GET | `api/onboarding/bank/{id}/profile` | Fetch profile |
| POST | `api/onboarding/bank/{id}/provenance` | Record/update provenance for an integration key |
| GET | `api/onboarding/bank/{id}/provenance` | List provenance records |
| GET | `api/onboarding/bank/{id}/provenance/summary` | `{total, verified, unverified, productionUnverified[]}` |

`{id}` accepts `onboarding_id` or `candidate_tenant_id`. Actor from
`X-Kore-Actor`. Error mapping: 400 validation, 404 unknown onboarding,
409 fail-closed rejection (unverified PRODUCTION).

## Audit

`BankProfileCreated` / `BankProfileUpdated` and
`IntegrationProvenanceRecorded` are emitted to `audit.audit_events`
(hash-chained, correlation-id mandatory) on every material change.
