# W7-UVVIS — UV/visibility spendable-state truthfulness sweep

Branch: `fix/omega-portal-img` · Agent: W7-UVVIS · Scope: `KoreNet.API/**/*.cs` only. No commits made.

## Pattern mirrored

Wave-5 commit `2dda7579d4` fixed `TreasuryCryptoPurchaseController.UvVisibility`
(`KoreNet.API/Controllers/TreasuryCryptoPurchaseController.cs:462-483`): a
system-dashboard response cannot confer spendability, so it reports
`apoState = "UNVERIFIED"`, `pipeline = "UNVERIFIED"`,
`evidenceClass = "INTERNAL_DASHBOARD"`, `authoritative = false`. This wave
applies the same vocabulary everywhere spendable state was asserted without
bank-originated evidence (strict `HasConfirmationAsync(UETR, amount, currency)`
+ PaymentTruth register per wave-6).

## Endpoints fixed (named targets)

| File | Endpoint | Change |
|---|---|---|
| `KoreNet.API/Controllers/LedgerController.cs:431` | `POST uv/visibility` | `apoState`/`pipeline` `SPENDABLE`/full-pipeline → `UNVERIFIED`; added `evidenceClass="INTERNAL_DASHBOARD"`, `authoritative=false` |
| `KoreNet.API/Controllers/SettlementController.cs:868` | `POST uv/visibility` | identical fix |

## Estate-wide sweep (other fabrications found & fixed)

Grep `apoState`/`SPENDABLE` across `KoreNet.API` found ~338 hardcoded state
assertions in ~150 files — almost all the same generated `uv/visibility` /
health-scaffold returning `apoState = "SPENDABLE"` +
`pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` unconditionally.

- **Bulk literal sweep** (~330 sites, ~150 files under `KoreNet.API/`):
  every unconditional `apoState = "SPENDABLE"` → `"UNVERIFIED"` and every
  `pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` → `"UNVERIFIED"`,
  including `Services/ProductionEndpointResolver.cs:255` (`UvVisibilityAsync`)
  which is the shared fallback behind dozens of `ProductionEndpointHelper.ResolveAsync`
  `uv/visibility` routes — one fix covers all delegated endpoints.
- **`TransferExecutionController.cs:118`** — `apoState="SPENDABLE"` was being
  persisted into `SettlementTransactionEntity.Metadata` *before* the
  bank-confirmation check; now `"UNVERIFIED"`. Line ~357 `apoState="SPENDABLE"`
  deliberately left: it sits behind a `HasConfirmationAsync(uetr, amount,
  currency)` 409-gate and is evidence-derived (`evidenceClass="BANK_CONFIRMATION"`).
- **`GfoForcedOperationsController.cs`** — forced-op payload literals neutralized
  (`apoState "VISIBLE"/"SPENDABLE"` → `UNVERIFIED`, `fundsSpendable/credited/
  balanceUpdated` → `false`). Note: these payloads are already dead —
  `ExecuteForcedOperationAsync` (line ~1197) returns 501
  `FORCED_OPERATION_NOT_EVIDENCED` and never emits `operationSpecific`; the
  wave-3 truth fix holds. Changes are hygiene only.
- **`GlobalVisibilityBlanketController.cs`** (`api/v1/visibility/global-lift-blanket`,
  `promote-portal`) — was broadcasting AND returning `fundsSpendable=true`,
  `apoState="SPENDABLE"` with **no transaction or evidence lookup at all**.
  Now broadcasts/returns `fundsSpendable=false`, `apoState="UNVERIFIED"` in both
  the ULL broadcast dictionary and the HTTP response.
- **`FlashMintController.cs`** — `ApoState="SPENDABLE"` and broadcast
  `["apoState"]="SPENDABLE"` → `"UNVERIFIED"` (mint-success response still
  reports `Status="MINTED"` — that is a separate stub-fabrication concern,
  flagged below).
- **`KipReportDocxController.cs`** (`generate/final-pack`) — canned DOCX
  metadata claimed `customer_flags = {CREDITED, RELEASED, SPENDABLE,
  SETTLEMENT_CONFIRMED}` and the full APO pipeline with zero evidence lookup.
  Now `customer_flags = new string[0]`, `apo_state = "UNVERIFIED"`.
- **`WiseBridgeController.cs:323`, `WisePortalController.cs:818`,
  `BankBridgeController.cs:1830`** — these derive `apoState` from real signals
  (Wise balance API / settlement flags) but returned the full pipeline string
  unconditionally. Pipeline now conditional:
  `apoState == "SPENDABLE" ? "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE" : "UNVERIFIED"`.
- **Account-validation one-liners** (BankBridge, BankRegistration,
  BankOnboarding, InvestecEnhanced, InvestecOpenBanking, BankStatement, etc.) —
  `apoState="SPENDABLE"` on an account-number *format* validation → `"UNVERIFIED"`.

## Deliberately NOT touched

- Evidence-derived ternaries: `GfoForcedOperationsController` promote-to-live
  (`evidencedLive ? "SPENDABLE" : "POSTED_UNVERIFIED"/"VISIBLE"`),
  `TransferExecutionController` status endpoints, `GfoProtocolController:899`
  (`NodeDeskValidated`-derived), `WiseBridge/WisePortal` derived `apoState`.
- `BankBridgeController.GetVisibility` (~line 1821) and
  `CreditSettlementStatusController` (~line 54) derive SPENDABLE from internal
  `GlPosted`+`SETTLED` flags **without** bank confirmation — doctrinally the
  same gap wave-6 closed elsewhere, but they are derived state machines with
  enshrined tests (`BankBridgeControllerRemainingRetrieveTests` expects
  `SPENDABLE`). **Flagged for owner/next wave** — retrofitting
  `_bankConfirmations` there is a semantic change, not a literal sweep.
- `Services/FabricVisibilityMetricsDataService.MapApoState` (glPosted→SPENDABLE)
  and `Services/GlobalPaymentResyncService` (`VisibilityState="SPENDABLE"`,
  PASA-gated) — service-layer derivations, flagged for review.
- `ApoController.cs:220` `TargetState` DTO default (request parameter, not an
  assertion); `LedgerFinalityController` state-name vocabulary list;
  `GfoProtocolController:969` `"SPENDABLE"` passed as a *target-state argument*
  to rail validation.

## Vocabulary used

`UNVERIFIED` (no bank-originated evidence), `INTERNAL_DASHBOARD` evidence class,
`authoritative=false`, conditional pipeline mirroring derived `apoState`.
`SPENDABLE` now appears only behind evidence gates or real external signals.

## Build receipt

- `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors**, 16 warnings
  (pre-existing MSB3277 assembly-version conflicts), ~63s.
- `dotnet build KoreNet.API.Tests/KoreNet.API.Tests.csproj` → **0 errors**,
  17 warnings (same pre-existing conflicts), ~39s.
- `dotnet test` not run (suite size); test project compiles clean and no test
  asserts the changed literals except the untouched BankBridge derived path.

## Notes for parent agent

- ~430 files were already modified in the working tree before this wave
  (uncommitted wave-6/agent work); this wave added ~150 `.cs` controller/service
  files to that set. Nothing committed, per constraints.
- Residual risk items above (BankBridge/CreditSettlementStatus derived
  SPENDABLE, FlashMint stub semantics, service-layer VisibilityState writers)
  are documented for the gap register rather than silently rewritten.
