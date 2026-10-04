# Vendor Onboarding (§19)

Domain layer over the universal onboarding engine for third-party vendors:
identity, ownership, contracts, services, jurisdictions, banking, tax,
insurance, security, privacy, certificates, integrations and criticality —
plus the vendor review battery (KYV, sanctions, compliance, security review,
third-party risk, privacy review).

## Spec → code map

| Concern | Implementation |
|---|---|
| Payload validation | `Engines/VendorAssessmentEngine.cs` → `ValidatePayload` |
| Tier classification | `VendorAssessmentEngine.ClassifyTier` — deterministic rules, most-severe first |
| Required reviews | `VendorAssessmentEngine.RequiredReviews` + `BaseReviews` mapping constant |
| Wizard completeness | `VendorAssessmentEngine.CompletenessScore` (0–100, N/A sections score full) |
| Initiation (public_portal + internal) | `Services/VendorService.cs` → `InitiateAsync` |
| Review recording | `VendorService.RecordReviewAsync` → appends `payload.reviews[]` |
| Review status | `VendorService.ReviewsStatusAsync` → required/completed/missing/allPassed |
| API surface | `Controllers/VendorController.cs` — `api/onboarding/vendor` |
| Persistence | `onboarding.applications` (kind=`VENDOR`, subtype=tier) + `sql/026_vendor.sql` |
| Tests | `UniversalOnboarding.Module.Tests/VendorTests.cs` |

## Tiers

`Strategic | Critical | High | Medium | Low` — deterministic, most-severe rule wins:

- **Strategic**: `strategic` flag OR annualSpend ≥ 10M
- **Critical**: `criticalService` OR (handlesPII AND annualSpend > 1M)
  OR dataAccess = `regulated` OR annualSpend ≥ 5M
- **High**: annualSpend > 1M OR dataAccess ∈ {confidential, pii}
  OR handlesPII OR privilegedAccess
- **Medium**: annualSpend > 100K OR dataAccess = `internal`
  OR paymentRelevant OR integrations declared
- **Low**: everything else

`reviewScores` (sanctionsHits > 0 → floor High; overallRisk rating) can only
escalate the tier — never downgrade.

App `risk_tier` mapping: Strategic/Critical → `HIGH`, High → `MEDIUM`,
Medium/Low → `LOW`. Subtype = tier (lowercase) for `?tier=` filtering.

## Required reviews

| Tier | Reviews |
|---|---|
| Strategic, Critical | all six: kyv, sanctions, compliance, security_review, third_party_risk, privacy_review |
| High | base five + privacy_review iff PII/confidential data access (fail-closed: required when payload unknown) |
| Medium | kyv, sanctions, compliance, third_party_risk (+ privacy_review iff PII) |
| Low | kyv, sanctions |

## Review lifecycle

`RecordReviewAsync` validates type ∈ the six known types and outcome ∈
`pass | fail | conditional`, appends `{type, outcome, reviewer, notes, at}` to
`payload.reviews[]`, mirrors the row into `vendor.reviews` on relational
stores, and audits:

- `VendorReviewRecorded` — every record
- `VendorReviewFailed` — on `fail`; transitions the app to REMEDIATION when the
  state machine allows (VERIFYING / UNDER_REVIEW / AWAITING_APPROVAL / DSM_VALIDATED)
- `VendorReviewsComplete` — once, when every required review holds a
  passing (`pass`/`conditional`) latest outcome

`allPassed` = every required review recorded AND none with latest outcome
`fail`.

## Channels

Allowed: `public_portal`, `admin`, `superadmin`, `tenant_admin`, `crm`,
`internal`, `bulk`, `assisted`, `relationship_manager`, `partner_referral`,
`invitation`. Anything else → `ArgumentException` → HTTP 400.

## Endpoints

| Method | Route | Purpose |
|---|---|---|
| POST | `api/onboarding/vendor` | initiate; body `{payload, entryChannel?, parentOnboardingId?, idempotencyKey?}` |
| POST | `api/onboarding/vendor/{id}/review` | record review `{reviewType, outcome, notes?}` (reviewer = X-Kore-Actor) |
| GET | `api/onboarding/vendor/{id}/reviews` | `{required, completed, missing, allPassed}` |
| GET | `api/onboarding/vendor/{id}` | application detail |
| GET | `api/onboarding/vendor?tier=` | list vendor applications by tier |

## Validation rules

`legalName`, `jurisdictions[]` non-empty, `services[]` non-empty, ownership
(`ownership.owners[]` or `owners[]` with names). When `paymentRelevant=true`:
`banking.bankName`, `banking.accountHolder`, and `iban` or `accountNumber`.
