# W3 — Stub Controller Remediation (PAY-SURFACES.md GAP-1, in-scope files)

Scope: `KorePayController.cs`, `FXController.cs`, `OnOffRampController.cs`,
`VisaDirectCardFundingController.cs`, `CryptoController.cs`,
`KoreChainController.cs` under `KoreNet.API/Controllers/`.
No commits made. `InternationalRailsController.cs` and `appsettings.json`
untouched.

Pattern followed: `PaymentsController.PostPaymentReport` (501 + canonical
pointer) and `GlobalPaymentEscrowOpsController` (dependency-absence → 503).
All `[Authorize]`/`[AllowAnonymous]` attributes preserved as-is.

## KorePayController.cs

| Endpoint | Before | Now | Dependency if blocked |
|---|---|---|---|
| `POST api/korepay/initiate` | Fabricated `KPAY-` id + `INITIATED`, no persistence | **501** `NOT_IMPLEMENTED` + `missingDependency` + `canonicalEndpoint: api/payments` | KorePay payment service / payment store (`services/korepay`) |
| `GET api/korepay/{paymentId}` | Unconditional `PROCESSING` | **501** `NOT_IMPLEMENTED` | KorePay payment status store |
| `POST api/korepay/{paymentId}/confirm` | Unconditional `CONFIRMED` | **501** `NOT_IMPLEMENTED` | KorePay payment confirmation handler |
| `POST api/korepay/{paymentId}/cancel` | Unconditional `CANCELLED` | **501** `NOT_IMPLEMENTED` | KorePay payment cancellation handler |
| `POST api/korepay/batch` | Fabricated batch id + `PROCESSING` | **501** `NOT_IMPLEMENTED` | KorePay batch payment service |
| `GET api/korepay/history` | Empty list (already honest) | Unchanged | — |

Note: `IPaymentService` (`Common.Fabric.Payments`) exists but requires
`FromAccount`/`ToAccount`/`PaymentMethod` fields the `KorePayInitiateRequest`
DTO does not carry, and offers no status/confirm/cancel/batch operations — so
blocked-501 with a pointer to the canonical `api/payments` surface was chosen
over a lossy partial wiring.

## FXController.cs

| Endpoint | Before | Now | Dependency if blocked |
|---|---|---|---|
| `POST api/fx/convert` | `COMPLETED` + invented rate 0.055/fee | **501** `NOT_IMPLEMENTED` | `FX.Module.Services.IFXService` (fx-gateway) — module not referenced by KoreNet.API |
| `GET api/fx/rates` | Hard-coded rate table | **501** `NOT_IMPLEMENTED` | same |
| `GET api/fx/rate/{from}/{to}` | Hard-coded rate 0.055 | **501** `NOT_IMPLEMENTED` | same |
| `POST api/fx/hedge` | Fabricated `ACTIVE` hedge + maturity | **501** `NOT_IMPLEMENTED` | same |
| `GET api/fx/hedges` | Empty list (already honest) | Unchanged | — |

## OnOffRampController.cs

| Endpoint | Before | Now | Dependency if blocked |
|---|---|---|---|
| `POST api/onofframp/on-ramp` | Fabricated `ONR-` id, invented crypto estimate, `PROCESSING` | **501** `NOT_IMPLEMENTED` | `OnOffRamp.Module.Services.IOnOffRampService` — module not referenced by KoreNet.API |
| `POST api/onofframp/off-ramp` | Fabricated `OFR-` id, invented fiat estimate, `PROCESSING` | **501** `NOT_IMPLEMENTED` | same |
| `GET api/onofframp/rates` | Hard-coded ramp rates | **501** `NOT_IMPLEMENTED` | same |
| `GET api/onofframp/transaction/{rampId}` | Unconditional `COMPLETED` | **501** `NOT_IMPLEMENTED` | same |
| `GET api/onofframp/history` | Empty list (already honest) | Unchanged | — |

## CryptoController.cs — WIRED (not blocked)

The controller already injected `ICryptoService`
(`KoreNet.API.Services`, registered in `Program.cs:1457`), which proxies to the
`korenet-crypto` cluster service (`/api/crypto/execute|status|validate`) and
reports `service_unavailable`/`UNKNOWN` on failure. All six endpoints now call
it via new helpers `ExecuteCryptoOperationAsync` / `IsCryptoServiceUnavailable`
/ `CryptoServiceUnavailable`; unreachable backend → **503** `UNAVAILABLE`
naming `korenet-crypto service`.

| Endpoint | Before | Now |
|---|---|---|
| `POST api/crypto/transfer` | Fabricated `0x…` txHash + `PENDING` | `ICryptoService.ExecuteAsync("transfer")`; passthrough of real backend result; 503 if unavailable |
| `GET api/crypto/balance/{address}` | Hard-coded zero balances | `ExecuteAsync("balance")`; 503 if unavailable |
| `GET api/crypto/transaction/{txHash}` | Hard-coded `CONFIRMED`, 12 confs, block 19000000 | `GetStatusAsync(txHash)`; 503 if unavailable |
| `POST api/crypto/wallet/create` | Fabricated `KWLT-` id + address | `ExecuteAsync("wallet_create")`; 503 if unavailable |
| `POST api/crypto/swap` | `COMPLETED` + invented rate 0.99/fee | `ExecuteAsync("swap")`; 503 if unavailable |
| `GET api/crypto/gas-estimate` | Hard-coded gwei prices | `ExecuteAsync("gas_estimate")`; 503 if unavailable |

## VisaDirectCardFundingController.cs

| Surface | Before | Now |
|---|---|---|
| `ULLBroadcastRequest.Status` DTO default (was line 974) | `"COMPLETED"` — every serialized record leaked a completed claim | Default `"UNKNOWN"`; callers must supply real state |
| `POST api/orchestrator/initiate` | Returned generated ids + `"initiated"` while only writing an audit entry — no orchestration executed | **501** `NOT_IMPLEMENTED`, `missingDependency: Card-funding orchestration workflow engine` (audit entry still written first) |
| `POST api/vault/master-sync` | Claimed `status:"synced"`, `syncStatus:"completed"` after only publishing a `MasterVault.SyncRequested` event | Honest `status:"REQUESTED"`, `syncStatus:"PENDING"`, `syncRequestPublished:true` |

Endpoints verified as already real and left unchanged: `escrow/lock`,
`escrow/release` (`IEscrowEngineService`), `card-gateway/visa-direct/push`
(`ICardNetworkService.AuthorizeAsync` + vault balance), `router/calculate`
(`IKoreRouterService`), `visa-direct/ull/broadcast` (`IULLComplianceBroadcastService`),
`balkc/ledger/sync` (`IKoreLedgerService`).

## KoreChainController.cs — status-label corrections (real ledger client throughout)

This controller already calls the real `IKoreChainLedgerClient`
(`AnchorAsync`/`BroadcastAsync`/`VerifyAnchorAsync`) and returns 503
`KoreChainUnavailable` on ledger failure — it was not a stub, but several
status strings overclaimed settlement semantics:

| Endpoint | Before | Now |
|---|---|---|
| `POST settlement/finalize` | `status:"Finalized"` | `status:"FINALIZATION_ANCHORED"` — records that the finalisation anchor + broadcast were written to KoreChain, not external settlement finality |
| `POST atomicswap/complete` | `status:"Completed"` | `status:"COMPLETION_ANCHORED"` — caller-asserted completion attestation anchored; swap completion not proven here |
| `POST atomicswap/refund` | `status:"Refunded"` | `status:"REFUND_ANCHORED"` — refund attestation anchored; funds movement not proven |
| `POST verify` | `chainState:"CONFIRMED"/"UNCONFIRMED"` | `chainState:"ANCHOR_VERIFIED"/"ANCHOR_UNVERIFIED"` — describes anchor verification only |
| `POST settlement/initiate`, `POST atomicswap/initiate`, `POST anchor` | `"Initiated"`/`"ANCHORED"` | Unchanged — already honest (initiation/anchor recorded) |

## Verification

- `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors** (17 pre-existing
  MSB3277 Azure.Identity version-conflict warnings, unrelated).
- Counts: **19 endpoints** remediated across 6 files —
  - 501 blocked: KorePay ×5, FX ×4, OnOffRamp ×4, VisaDirect initiate ×1 = **14**
  - Wired to real service: Crypto ×6 = **6**
  - Honest-status corrections: KoreChain ×4, VisaDirect DTO/sync ×2 = **6**
  - (overlap: VisaDirect initiate counted in 501; totals per-endpoint = 26 rows)
- Out of GAP-1 scope but same stub pattern remains in other controllers
  (`PayLockXController`, `TreasuryBookingController`, `TokenController`,
  `StablecoinApiController`, `FlashLoanController`, `KmaController`,
  `QuestController`, `HummingbirdController`, `GlobalMeshController`,
  `KoreTunnelController`, `Parallel10/30ExecutionController`,
  `TreasuryCryptoController`, `BondsExtendedController`, `ApoController`) —
  flagged for follow-up waves.
