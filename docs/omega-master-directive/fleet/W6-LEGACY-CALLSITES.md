# W6-LEGACY-CALLSITES — Strict Bank-Confirmation Contract Migration

**Scope:** migrate every live `IBankConfirmationLookup.HasConfirmationAsync` call site off the
loose UETR-only overload onto the strict `HasConfirmationAsync(uetr, amount, currency)` overload
added in wave 5 (`W5-SMALL-FIXES.md` §3), or gate the claim where evidence identity is unavailable.
No git commit made.

**Method:** `rg 'HasConfirmationAsync|IBankConfirmationLookup' --glob '*.cs'` across the repo.
The only implementation is `Fabric.Data/Repositories/InwardConfirmationLookup.cs`
(registered `KoreNet.API/Program.cs:723`). The `kapi-ctx2/` tree is an untracked scratch copy of
the same sources (not part of the build); its hits were catalogued but not edited.

**Build verification:** `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors**,
12 warnings (pre-existing MSB3277 Azure.Identity version conflicts, unrelated). All touched
files live in KoreNet.API; Fabric.Data was not modified this wave.

---

## Call-site catalog

### Migrated to strict overload (UETR + amount + currency all available)

| File | Line(s) | Endpoint / context | Evidence identity source |
|---|---|---|---|
| `KoreNet.API/Controllers/TransferExecutionController.cs` | 52 | `RefuseWithoutBankConfirmationAsync` helper — gates `post`, `postToCustomerAndGL`/`~/api/settlement/postToCustomerAndGL`, `credit` | `SettlementTransactionEntity` (Uetr, Amount, Currency) |
| same | 124 | `POST api/v1/transfers/execute` — pre-post confirmation before minting POSTED row | entity populated from request amount/currency |
| same | 185 | `GET api/v1/transfers/status` — `bankConfirmed` drives `apoState=SPENDABLE`/`evidenceClass` | entity |
| same | 267 | `PostSettlementGlAsync` (post + postToCustomerAndGL) — GL-post gate | entity |
| same | 335 | `POST api/v1/transfers/credit` — SETTLED/beneficiary-credit claim | entity |
| same | 385 | `GET api/v1/transfers/track` — gpiStatus/apoState/timeline CREDITED stage | entity |
| `KoreNet.API/Controllers/SettlementController.cs` | ~302 | `POST /api/vault/rebind` — vault-delivery milestone gate | `settlement` entity; added `CancellationToken ct` action param |
| `KoreNet.API/Controllers/LedgerController.cs` | 225 | `PUT api/v1/ledger/update-status` — GlPosted set/clear gate (set requires confirmation; clear refused when evidenced) | `transaction` entity; uses `HttpContext.RequestAborted` (action has no ct param) |
| same | ~570 | `GET api/v1/ledger/balance` — spendable-balance derivation | restructured: dedupe key changed from UETR-only to `(Uetr, Amount, Currency)` tuple so two rows sharing a UETR but differing in amount/currency are evaluated independently; spendable sum now requires a strict match per row |
| `KoreNet.API/Controllers/GfoForcedOperationsController.cs` | ~290 | `POST /api/v1/payments/promote-to-live` — LIVE/SPENDABLE evidence check | `transaction` entity |
| `KoreNet.API/Workers/AckRetrievalWorker.cs` | ~146 | retrieval cycle step 1 — "evidence arrived since last cycle" early-exit | `txn` entity; a confirmation for a different amount/currency no longer ends retrieval for this payment |

Already strict before this wave (wave-5, unchanged):
`SettlementController.cs:558` (`api/treasury/booking/post-query`) and `:662`
(`post-query/batch`).

### Not migrated — none

Every live call site had the instructed amount and currency on the loaded
`SettlementTransactionEntity` (or request model), so **no site required the
PENDING_EVIDENCE/UNVERIFIED fallback**. No amount/currency was fabricated anywhere;
the strict overload's null-filter semantics were not exploited to smuggle UETR-only
checks back in.

### Interface / implementation (unchanged)

- `Fabric.Data/Repositories/IBankConfirmationLookup.cs` — both overloads retained;
  loose overload remains for backward compatibility.
- `Fabric.Data/Repositories/InwardConfirmationLookup.cs` — loose overload delegates
  with null filters; strict overload unchanged.

## SettlementController alias/rebind audit (task item 3)

- `POST /api/vault/rebind` (`RebindVault`, ~line 280): canonical route, already
  bank-gated; now strict. It performs an internal vault-delivery milestone only and
  already reports `evidenceClass="INTERNAL_VAULT_DELIVERY"`, `beneficiaryCredit=false`.
- `POST api/treasury/booking/post-query` + `/batch` (~lines 528-742): the "~497 alias"
  region flagged in the task — gated by wave 5 on the strict overload; verified
  unchanged and correct (400 on missing Uetr/non-positive Amount/empty Currency;
  409 `BANK_CONFIRMATION_REQUIRED` fail-closed on null lookup).
- `POST api/v1/settlement/create` → delegates to `InitiateSettlement`; creates a
  `PENDING_SETTLEMENT` row only — asserts no settlement finality or beneficiary
  credit. No evidence bypass.
- `POST api/settlement/create` → creates `SETTLEMENT_PENDING_GL_POST` row only —
  pending claim, no bank-evidence assertion.
- `PostToCustomerAndGL` on this controller is `[NonAction]`; the live route
  `~/api/settlement/postToCustomerAndGL` is served by `TransferExecutionController`,
  which is gated (strict, line 267 via helper at line 52).
- `GET api/treasury/booking/released-to-beneficiary`: read-only candidate list,
  asserts no state — correctly ungated.
- No alias endpoint found that rebinds a settlement claim around the canonical
  evidence path.

## Out-of-scope observations (flagged, not edited)

- `LedgerController.UvVisibility` (~line 438) and `SettlementController.UvVisibility`
  (~line 875) still return hardcoded `apoState="SPENDABLE"` /
  `pipeline="VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` — the same fabricated-
  spendable pattern wave 5 fixed in `TreasuryCryptoPurchaseController`. Not a
  `HasConfirmationAsync` call site; recommend a follow-up wave.
- `kapi-ctx2/` contains stale copies of the pre-migration sources; it is untracked
  scratch, not built — no action taken.
- `Common.Fabric` `TreasuryCryptoPurchaseOrchestrator` intent-level `COMPLETED`
  overstatement noted in W5-SMALL-FIXES remains open (out of scope).

## Files changed

- `KoreNet.API/Controllers/SettlementController.cs` — RebindVault strict check + ct param.
- `KoreNet.API/Controllers/TransferExecutionController.cs` — 6 call sites → strict.
- `KoreNet.API/Controllers/LedgerController.cs` — UpdateStatus strict; GetBalance
  per-(UETR,amount,currency) strict matching.
- `KoreNet.API/Controllers/GfoForcedOperationsController.cs` — promote-to-live strict.
- `KoreNet.API/Workers/AckRetrievalWorker.cs` — evidence-arrival check strict.

## Verification

- `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors**, 12 warnings
  (pre-existing MSB3277 Azure.Identity conflicts only).
- Post-edit grep: zero remaining `HasConfirmationAsync(uetr, ct)`-style loose
  call sites in tracked `*.cs` outside the interface/implementation pair.
