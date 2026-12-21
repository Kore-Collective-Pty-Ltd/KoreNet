# W5-SMALL-FIXES — Confirmation-Match Hardening + Treasury Booking Alias Gate

**Scope:** follow-up to `W4-STUB-CTRL-B.md` (TreasuryCryptoPurchaseController audit, SettlementController treasury booking post-query alias) and `W3-FORCE-GAP.md`/`CONSOLIDATED-GAPS.md` (`HasConfirmationAsync` amount/currency gap; evidence-doc endpoints under routine auth). No git commit made.

**Build verification:** `dotnet build KoreNet.API/KoreNet.API.csproj` — **0 errors** (14 pre-existing MSB3277 Azure.Identity version-conflict warnings, unrelated).

---

## 1. `KoreNet.API/Controllers/TreasuryCryptoPurchaseController.cs` — audited, one fix applied

The `treasury/crypto/*` surface was already wired to the real
`ITreasuryCryptoPurchaseOrchestrator` (`Common.Fabric/DependencyInjection.cs:884`),
which is registered with real dependencies: `FabricDataTreasuryCryptoPurchaseRepository`
(HTTP client to Fabric.Data), `CitiFedwireConnector` (real HTTPS to Citi Fedwire API —
its fabricated-ack branch was already fail-closed in a prior wave), `KoreLiquidityExchangeAdapter`,
`Erc20WithdrawalService`, `TreasuryCryptoComplianceService`, `TreasuryCryptoWhitelistService`.
No 501/`missingDependency` retrofit was required — nothing on this surface fabricates
purchase/settlement success.

| Endpoint | Finding | Action |
|---|---|---|
| `POST usd/intent`, `{id}/approve`, `{id}/execute`, `GET {id}`, `GET {id}/audit` | Real orchestrator path: idempotency, dual-control LICK-signed approvals, whitelist + compliance checks, fail-closed connector errors | Unchanged |
| `POST internal/auto-execute` | Already retired — returns **410 `AUTO_APPROVAL_RETIRED`** | Unchanged |
| `POST uv/visibility` | Returned hardcoded `apoState="SPENDABLE"`, `pipeline="VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` regardless of evidence — the same fabricated-spendable pattern W3 removed from `VisibilityController` | Now reports `apoState="UNVERIFIED"`, `pipeline="UNVERIFIED"`, `evidenceClass="INTERNAL_DASHBOARD"`, `authoritative=false`. Real dashboard metrics retained. |
| `GET health|readiness|metrics`, `POST lick/authenticate`, `gfo/execute`, `cross-integration/sync`, `orchestrator/execute` | Helper/resolve endpoints per W4 convention | Unchanged |

**Residual (out of edit scope):** `TreasuryCryptoPurchaseOrchestrator.ExecuteIntentAsync`
marks the intent `COMPLETED` even when the on-chain confirmation wait times out
(`Common.Fabric/Services/TreasuryCryptoPurchase/TreasuryCryptoPurchaseOrchestrator.cs:804-828`)
— the withdrawal row truthfully records `CONFIRMED_ONCHAIN`, but the intent-level
status overstates finality. Flagged for a follow-up wave (Common.Fabric not in scope).

## 2. `KoreNet.API/Controllers/SettlementController.cs` — treasury booking post-query alias gated

The `api/treasury/booking/post-query*` endpoints (the "~497 alias" region; now lines ~528-760)
delegated to `ITreasuryBookingPostQueryService`, whose `CreateDynamicsPostEntryAsync`
writes Dynamics fields asserting `msdyn_postingstatus="BENEFICIARY_LEDGER_CREDITED"`,
`msdyn_visibilitystatus="SPENDABLE"`, `msdyn_apostate="SPENDABLE"` — beneficiary-credit
evidence produced under routine `[Authorize]` with **no bank-confirmation check**,
bypassing the gate the main settlement paths (`TransferExecutionController` post/credit,
`LedgerController`, `/api/vault/rebind`) now enforce.

| Endpoint | Before | After |
|---|---|---|
| `POST api/treasury/booking/post-query` | Any authenticated caller could mint posting evidence for arbitrary KoreId/UETR/amount | **400** on missing Uetr/non-positive Amount/empty Currency; **409 `BANK_CONFIRMATION_REQUIRED`** unless `IBankConfirmationLookup.HasConfirmationAsync(uetr, amount, currency)` matches; responses carry `evidenceClass="BANK_CONFIRMATION"` |
| `POST api/treasury/booking/post-query/batch` | Same bypass, per item | Each transaction individually gated; unconfirmed items are refused and reported in `refused[]` (`BANK_CONFIRMATION_REQUIRED`), confirmed subset only is posted; **409** when none qualify; response carries `refusedCount`, `refused`, `evidenceClass` |
| `GET api/treasury/booking/released-to-beneficiary` | Read-only candidate list (service currently returns empty) | Unchanged — routine auth is correct for a read; it asserts no settlement state |

Fail-closed: `_bankConfirmations` null ⇒ 409. Lookup failure throws ⇒ 500, never a silent pass.

## 3. `IBankConfirmationLookup` — amount/currency matching added

Files: `Fabric.Data/Repositories/IBankConfirmationLookup.cs`,
`Fabric.Data/Repositories/InwardConfirmationLookup.cs` (the wave-3 implementation,
registered `Program.cs:723`; single implementation in the live tree).

- New overload `HasConfirmationAsync(string? uetr, decimal? amount, string? currency, CancellationToken ct)`.
  The credit-grade predicate (ACSC/CREDITED/SETTLED/COMPLETED or PACS002/MT910/
  CREDIT_ADVICE/CAMT054/IMAD minus RJCT/RJCK/REJECTED) is unchanged; when amount/currency
  are supplied the row must additionally match — `TRY_CAST(amount AS decimal(38,10))`
  against the bank's exact decimal string, and case/whitespace-insensitive currency.
  NULL/unparseable amount or mismatched currency ⇒ no match (fail-closed).
- Legacy `HasConfirmationAsync(uetr, ct)` retained as a backward-compatible overload
  delegating with null filters (UETR-only semantics preserved).

**Call-site status:** the new strict overload is used by the SettlementController
post-query gate (this wave). Remaining call sites still on the legacy UETR-only
overload — all have amount/currency available on the entity and should migrate in a
follow-up (files owned by other waves, not edited here):
`SettlementController.cs:~301` (vault rebind), `LedgerController.cs:225,566`,
`TransferExecutionController.cs:52,124,185,267,335,385`,
`GfoForcedOperationsController.cs:290`, `Workers/AckRetrievalWorker.cs:143`.

## 4. Evidence-doc endpoints auth posture

- **`usa/withdrawal-ready/{eventId}` and `usa/treasury-booking/{eventId}`**
  (`SettlementAuthorityController.cs:1125,1167`) emit evidence-grade documents
  (withdrawal-ready confirmation / treasury booking instruction) under routine
  class-level `[Authorize]` — same gap W3 fixed for `generate-synthetic-mt910`,
  `assert-finality`, `generate-assertion` via `[Authorize(Policy = "ZeroTrust")]`.
  **Not remediated here: `SettlementAuthorityController.cs` is outside this wave's
  edit scope.** Recommendation for the owning wave: add
  `[Authorize(Policy = "ZeroTrust")]` to both endpoints (JWT roles claim + client
  certificate, per `Program.cs`), matching the W3 evidence-asserting convention.
- SettlementController `api/treasury/booking/*` endpoints are now evidence-gated by
  bank confirmation (section 2) rather than ZeroTrust — appropriate because they are
  operational posting triggers bound to a specific evidenced payment, and the
  confirmation requirement is the stronger, payment-scoped control.

## Files changed

- `Fabric.Data/Repositories/IBankConfirmationLookup.cs` — added strict overload.
- `Fabric.Data/Repositories/InwardConfirmationLookup.cs` — strict amount/currency match; legacy overload delegates.
- `KoreNet.API/Controllers/SettlementController.cs` — post-query + batch endpoints gated on bank confirmation; request validation; `evidenceClass`/`refused` fields. No other regions touched.
- `KoreNet.API/Controllers/TreasuryCryptoPurchaseController.cs` — `uv/visibility` no longer claims `SPENDABLE`.

## Verification

- `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors**, 14 warnings (pre-existing MSB3277 Azure.Identity conflicts).
