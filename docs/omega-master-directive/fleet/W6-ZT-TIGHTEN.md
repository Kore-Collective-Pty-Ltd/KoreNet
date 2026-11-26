# W6-ZT-TIGHTEN — ZeroTrust hardening on withdrawal-ready + treasury-booking evidence surfaces

Branch: `fix/omega-portal-img` · Agent: W6-ZT-TIGHTEN · Scope: `*.cs`/`*.py` only.

## Flagged endpoints found

### Group 1 — `usa/withdrawal-ready` + `usa/treasury-booking` (SettlementAuthorityController)

| Endpoint | File:line (pre-edit) | Pre-edit auth |
|---|---|---|
| `POST api/settlement-authority/usa/withdrawal-ready/{eventId}` → `GenerateWithdrawalReadyConfirmation` | `KoreNet.API/Controllers/SettlementAuthorityController.cs:1125` | class-level `[Authorize]` only |
| `POST api/settlement-authority/usa/treasury-booking/{eventId}` → `GenerateTreasuryBookingInstruction` | `KoreNet.API/Controllers/SettlementAuthorityController.cs:1167` | class-level `[Authorize]` only |

Both mint evidence-grade documents (withdrawal-ready confirmation / treasury booking
instruction) that can be used to claim settlement — the exact gap W5-SMALL-FIXES §4
flagged as "same gap W3 fixed for `generate-synthetic-mt910`, `assert-finality`,
`generate-assertion`".

### Group 2 — treasury-booking evidence-doc / readiness surfaces

| Endpoint | File:line | Assessment |
|---|---|---|
| `POST api/settlement/treasury/booking/post-query` (`SettlementController.cs:528`) | Wave-5 gated on bank confirmation (`HasConfirmationAsync` strict UETR+amount+currency, fail-closed 409) | **Not ZeroTrust-gated — by design.** W5 report §4: these are operational posting triggers bound to a specific evidenced payment; the payment-scoped bank-confirmation requirement is the stronger control. Left unchanged. |
| `POST api/treasury/booking/post-query/batch` (`SettlementController.cs:632`) | Same per-item bank-confirmation gate | Same justification. Unchanged. |
| `GET api/treasury/booking/released-to-beneficiary` (`SettlementController.cs:747`) | class-level `[Authorize]` | Read-only operational queue listing (KoreId/UETR/amount/beneficiary) feeding the post-query triggers. Not an evidence-minting or evidence-document endpoint; routine authenticated read is consistent with sibling read endpoints. Left unchanged — flagged here for visibility. |
| `TreasuryBookingController` (`api/treasury/*`) | `TreasuryBookingController.cs` | `booking-post-query`, `vault-to-account-transfer`, `booking/{bookingId}` all return truthful `501 NOT_IMPLEMENTED` — no evidence data emitted. `health`, `readiness`, `metrics` are `[AllowAnonymous]` but return only liveness/readiness counters, no payment/evidence data — correctly anonymous per task rules. `uv/visibility` returns aggregate (non-payment-scoped) visibility under class `[Authorize]`; not an evidence-doc endpoint. No ZeroTrust attribute applied. **Observation for a future truth wave:** `uv/visibility` still hardcodes `apoState = "SPENDABLE"` (line ~159) — same class of issue W5 fixed in `TreasuryCryptoPurchaseController`; recommend a truth-labeling follow-up, out of this wave's auth scope. |

## Gate applied

Mirrored the W3 mechanism exactly — `[Authorize(Policy = "ZeroTrust")]` (JWT `roles`
claim + client certificate; policy registered at `KoreNet.API/Program.cs:1825`,
served by `JwtBearer` + `Certificate` auth schemes and
`AgentApiKeyZeroTrustBridgeMiddleware`):

- `SettlementAuthorityController.cs` — `usa/withdrawal-ready/{eventId}`: added
  `[Authorize(Policy = "ZeroTrust")]`, `ProducesResponseType(403)`, and the standard
  evidence-asserting doc comment.
- `SettlementAuthorityController.cs` — `usa/treasury-booking/{eventId}`: same.

No existing gate weakened; class-level `[Authorize]` retained underneath (policy is
additive/stricter).

## Caller / test impact

- `KoreNet.API.Tests`: no tests reference `withdrawal-ready`, `treasury-booking`,
  `GenerateWithdrawalReadyConfirmation`, or `GenerateTreasuryBookingInstruction`.
- `user-portal` frontend: no references to either route.
- ZeroTrust requires JWT roles claim + client cert; legitimate sovereign/ops callers
  already hold these for the sibling ZeroTrust-gated USA endpoints
  (`generate-assertion`, `assert-finality`).

## Verification receipts

- `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors**, 12 warnings
  (all pre-existing MSB3277 Azure.Identity version conflicts).
- `dotnet test KoreNet.API.Tests --filter FinancialControllerAuthorizationGuardTests`
  → **Passed: 17/17**, 0 failed (450 ms).

## Files changed

- `KoreNet.API/Controllers/SettlementAuthorityController.cs` — ZeroTrust policy +
  403 response + doc comments on the two `usa/*` evidence endpoints (~lines 1122–1135,
  1169–1182).

No commits made.
