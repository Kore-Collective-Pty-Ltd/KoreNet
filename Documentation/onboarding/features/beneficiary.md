# Beneficiary Onboarding (§22)

Spec-to-code map for the beneficiary domain layer in `UniversalOnboarding.Module`.

## Files

| File | Role |
|---|---|
| `Engines/BeneficiaryRulesEngine.cs` | Pure rules: payload validation, instrument fingerprint, risk tier |
| `Services/BeneficiaryService.cs` | Orchestration: initiate, state actions, sanctions screening, queries (`IScopedService` — auto-registered) |
| `Controllers/BeneficiaryController.cs` | REST surface under `api/onboarding/beneficiary` |
| `sql/025_beneficiary.sql` | Comment-only — `onboarding.applications` covers persistence |
| `UniversalOnboarding.Module.Tests/BeneficiaryTests.cs` | Validation, fingerprint dedup, sanctions, lifecycle, block→RESTRICTED |

## Captured fields (payload_json)

`name`, `type`, `jurisdiction`, `bank{name,bic,jurisdiction,country}`,
`branch{code,routingNumber,jurisdiction,country}`, `accountNumber`, `iban`,
`bic`/`swift`, `routingNumber`, `wallet` (string or `{address,network}`),
`currency`, `purpose`, `relationship`, `limits{...}`, plus engine-written
`fingerprint`, `duplicateOf[]`, `sanctions{hits,result,screenedAt,screenedBy}`.

## Validation (`ValidatePayload`)

- `name`, `currency`, `purpose` required.
- At least one payment instrument: `iban` **or** `accountNumber`+`bic`/`swift`
  **or** `wallet`. Fails closed with the full error list (HTTP 400).

## Fingerprint (`Fingerprint`)

`SHA256( lower(trim(iban|accountNumber)) | lower(trim(bic)) | lower(trim(wallet)) )`
via `DsmHasher.HashCanonical`. Case/whitespace-insensitive.

## Risk tiers (`RiskScore`)

Precedence CRITICAL > HIGH > MEDIUM > LOW:

| Tier | Condition |
|---|---|
| CRITICAL | `sanctionsHits > 0`, or beneficiary/bank/branch jurisdiction ∈ {KP, IR, CU, SY} |
| HIGH | fingerprint matches a live BENEFICIARY application (state ∉ {REJECTED, TERMINATED, ARCHIVED}) |
| MEDIUM | purpose contains cash/crypto-mixing keywords, or `relationship` missing |
| LOW | otherwise |

## State mapping (domain → universal FSM §9)

| Action | From → To | Mechanism |
|---|---|---|
| `verify` | STARTED/DRAFT → VERIFYING (PENDING_VERIFICATION) | `OnboardingService.SubmitAsync` |
| `approve` | VERIFYING/UNDER_REVIEW → AWAITING_APPROVAL → APPROVED (VERIFIED→APPROVED) | `AdvanceReviewAsync` + `ApproveAsync("final")` |
| `activate` | APPROVED/SUSPENDED/RESTRICTED → ACTIVE | direct state set + `state_events` + audit |
| `restrict` | ACTIVE/APPROVED → RESTRICTED | direct set + event + audit |
| `suspend` | ACTIVE/RESTRICTED → SUSPENDED | direct set + event + audit |
| `block` | live states → RESTRICTED, reason `"blocked"` | direct set + event + audit (BLOCKED is a domain alias, not a universal state) |
| `archive` | any non-ARCHIVED → ARCHIVED | direct set + event + audit |

`activate` uses a direct transition because the universal FSM routes
APPROVED through the provisioning pipeline (BLUEPRINT_GENERATED → … →
READY_FOR_ACTIVATION → ACTIVE), which does not apply to lightweight
beneficiary records — a documented domain shortcut.

## Endpoints

| Method | Route | Purpose |
|---|---|---|
| POST | `api/onboarding/beneficiary` | `{payload, parentOnboardingId?, entryChannel?}` → validate, dedup, initiate (kind=BENEFICIARY, default channel `tenant_admin`) |
| POST | `api/onboarding/beneficiary/{id}/action` | `{action}` → domain lifecycle transition |
| POST | `api/onboarding/beneficiary/{id}/sanctions` | `{hits}` → record screening result + recompute risk |
| GET | `api/onboarding/beneficiary/{id}` | detail (onboardingId or candidateTenantId) |
| GET | `api/onboarding/beneficiary` | list, `?tenantId` (parent OB-… or TEN-…), `?state`, `?take` |

Actor via `X-Kore-Actor` header. Audit actions: `BeneficiaryDuplicateDetected`,
`BeneficiarySanctionsScreened`, `State:<to>` per transition.
