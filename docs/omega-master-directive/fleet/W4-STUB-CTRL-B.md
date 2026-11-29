# W4 — Stub Controller Remediation, Batch B (PAY-SURFACES.md GAP-1, remaining in-scope files)

Scope: `PayLockXController.cs`, `TreasuryBookingController.cs`, `TokenController.cs`,
`StablecoinApiController.cs`, `FlashLoanController.cs`, `KmaController.cs`,
`QuestController.cs`, `HummingbirdController.cs`, `GlobalMeshController.cs`,
`KoreTunnelController.cs`, `Parallel10ExecutionController.cs`,
`Parallel30ExecutionController.cs`, `TreasuryCryptoController.cs`,
`BondsExtendedController.cs`, `ApoController.cs` under `KoreNet.API/Controllers/`.
No commits made. `InternationalRailsController.cs` and `appsettings.json`
untouched. No partial-class siblings exist for any of these controllers.

Pattern followed: identical to W3-STUB-CTRL.md — real registered service where
reachable (503 `UNAVAILABLE` on `service_unavailable`), otherwise HTTP 501
`NOT_IMPLEMENTED` with `missingDependency`. All `[Authorize]`/`[AllowAnonymous]`
attributes preserved as-is; request DTO shapes unchanged.

## PayLockXController.cs — blocked 501 ×5

| Endpoint | Before | Now | Dependency |
|---|---|---|---|
| `POST api/paylockx/lock` | Fabricated `PLX-` id + `LOCKED` + 24h expiry | **501** `NOT_IMPLEMENTED` | PayLockX payment-lock / escrow service |
| `POST api/paylockx/lock/{lockId}/release` | Unconditional `RELEASED` | **501** `NOT_IMPLEMENTED` | same |
| `POST api/paylockx/lock/{lockId}/extend` | Unconditional `EXTENDED` + invented expiry | **501** `NOT_IMPLEMENTED` | same |
| `GET api/paylockx/lock/{lockId}` | Unconditional `LOCKED` | **501** `NOT_IMPLEMENTED` | same |
| `POST api/paylockx/escrow` | Fabricated `PLX-ESC-` id + `ESCROWED` | **501** `NOT_IMPLEMENTED` | same |

`GET locks` returned an empty list (already honest) — unchanged. Health /
readiness / metrics / lick / uv / gfo / cross-integration / orchestrator
unchanged.

## TreasuryBookingController.cs — blocked 501 ×3

| Endpoint | Before | Now | Dependency |
|---|---|---|---|
| `POST api/treasury/booking-post-query` | Fabricated `BOOK-` id, 7× `POSTED`/`SPENDABLE` ledger results, `CreditedStatus=true`, `RELEASED_TO_BENEFICIARY_LEDGER` posting type | **501** `NOT_IMPLEMENTED` | Treasury booking ledger posting service |
| `POST api/treasury/vault-to-account-transfer` | Fabricated `XFER-` id + `COMPLETED` + `SPENDABLE`/credited visibility | **501** `NOT_IMPLEMENTED` | same |
| `GET api/treasury/booking/{bookingId}` | Unconditional `COMPLETED`, `SPENDABLE`, `PostedLedgers=7` | **501** `NOT_IMPLEMENTED` | same |

## TokenController.cs — WIRED (not blocked)

`ITokenService` (`KoreNet.API.Services`, registered `Program.cs:1479`) proxies to
the `korenet-tokens` cluster service and reports `service_unavailable`/`UNKNOWN`
on failure. All six endpoints now call it via new helpers
`ExecuteTokenOperationAsync` / `IsTokenServiceUnavailable` /
`TokenServiceUnavailable` (same shape as CryptoController's W3 helpers);
unreachable backend → **503** `UNAVAILABLE` naming `korenet-tokens service`.

| Endpoint | Before | Now |
|---|---|---|
| `POST api/token/create` | Fabricated `TKN-` id, `0x…` contract, `DEPLOYED` | `ExecuteAsync("create")`; passthrough; 503 if unavailable |
| `POST api/token/{tokenId}/mint` | Fabricated txHash + `MINTED` | `ExecuteAsync("mint")`; 503 |
| `POST api/token/{tokenId}/burn` | Fabricated txHash + `BURNED` | `ExecuteAsync("burn")`; 503 |
| `POST api/token/{tokenId}/transfer` | Fabricated txHash + `COMPLETED` | `ExecuteAsync("transfer")`; 503 |
| `GET api/token/{tokenId}` | Unconditional `ACTIVE` | `GetStatusAsync(tokenId)`; 503 |
| `GET api/token/{tokenId}/balance/{address}` | Hard-coded `balance=0` | `ExecuteAsync("balance")`; 503 |

## StablecoinApiController.cs — blocked 501 ×6 + DI fix

**DI defect fixed:** the controller injected `KoreNet.API.Services.IStablecoinService`,
which is **not registered** in `Program.cs` (only
`Stablecoin.Module.Services.IStablecoinService` is, line 2017) — every endpoint
previously failed DI resolution at runtime. The unregistered proxy dependency
was removed. The registered module service was evaluated and rejected for
wiring: `MintAsync`/`BurnAsync` require an `AuthorizationCode` the request DTOs
do not carry, `TransferAsync`/`GetBalanceAsync` take `walletId` (not the
`address`/`FromAddress` fields supplied), there is no supply or redeem
operation, and mint/burn hit a real backend that cannot be truthfully invoked
without the authorization code — so all six endpoints return **501**
`NOT_IMPLEMENTED` naming the missing dependency.

| Endpoint | Before | Now |
|---|---|---|
| `POST api/stablecoin/mint` | Fabricated `MINT-` id, txHash, `MINTED`, collateral claim | **501** `NOT_IMPLEMENTED` |
| `POST api/stablecoin/burn` | Fabricated `BURN-` id, txHash, `BURNED`, collateral release | **501** `NOT_IMPLEMENTED` |
| `POST api/stablecoin/transfer` | Fabricated `STXF-` id, txHash, `COMPLETED` | **501** `NOT_IMPLEMENTED` |
| `GET api/stablecoin/supply/{stablecoinType}` | Fabricated `collateralRatio=1.0`, `pegPrice=1.0` | **501** `NOT_IMPLEMENTED` |
| `GET api/stablecoin/balance/{address}` | Hard-coded `balance=0` | **501** `NOT_IMPLEMENTED` |
| `POST api/stablecoin/redeem` | Fabricated `RDM-` id, `REDEEMED`, fiat release claim | **501** `NOT_IMPLEMENTED` |

## FlashLoanController.cs — WIRED (not blocked)

`IFlashLoanService` (`KoreNet.API.Services`, registered `Program.cs:1460`)
proxies to `korenet-flashloan`; same 503-on-unavailable helpers as above.

| Endpoint | Before | Now |
|---|---|---|
| `POST api/flashloan/initiate` | Fabricated `FL-` id, invented 0.09% fee, all-true validations, `INITIATED` | `ExecuteAsync("initiate")`; 503 |
| `POST api/flashloan/{loanId}/execute` | `SIMULATED_SETTLED` + fake txHash/block/gas/`repaid=true` | `ExecuteAsync("execute")`; 503 |
| `POST api/flashloan/{loanId}/settle` | `SIMULATED_COMPLETED` + fake settlementHash/`repaymentVerified` | `ExecuteAsync("settle")`; 503 |
| `GET api/flashloan/{loanId}` | Unconditional `COMPLETED` | `GetStatusAsync(loanId)`; 503 |
| `GET api/flashloan/pools` | Hard-coded pool table with invented fee rates | `ExecuteAsync("pools")`; 503 |
| `POST api/flashloan/validate` | Fabricated all-passed compliance/risk checks | `ExecuteAsync("validate")`; 503 |

## KmaController.cs — WIRED (not blocked)

`IKmaService` (`KoreNet.API.Services`, registered `Program.cs:1465`) proxies to
`korenet-kma`; same helper pattern.

| Endpoint | Before | Now |
|---|---|---|
| `POST api/kma/register` | Fabricated `KMA-`/`KSAFE-`/`KVLT-` ids, `ACTIVE` wallet+vault | `ExecuteAsync("register")`; 503 |
| `GET api/kma/{kmaId}` | Fabricated `ACTIVE` wallet/vault derived from id | `GetStatusAsync(kmaId)`; 503 |
| `POST api/kma/{kmaId}/deposit` | Fabricated `DEP-` id + `COMPLETED` | `ExecuteAsync("deposit")`; 503 |
| `POST api/kma/{kmaId}/withdraw` | Fabricated `WDR-` id + `PROCESSING` | `ExecuteAsync("withdraw")`; 503 |
| `GET api/kma/{kmaId}/balance` | Hard-coded zero balances | `ExecuteAsync("balance")`; 503 |
| `POST api/kma/{kmaId}/transfer` | Fabricated `KMAT-` id + `COMPLETED` | `ExecuteAsync("transfer")`; 503 |

## QuestController.cs — blocked 501 ×4

| Endpoint | Before | Now |
|---|---|---|
| `POST api/quest/create` | Fabricated `QST-` id + `ACTIVE` | **501** `NOT_IMPLEMENTED` (quest-console/quest-dashboard services exist but are not wired to this API) |
| `GET api/quest/{questId}` | Unconditional `IN_PROGRESS` | **501** |
| `POST api/quest/{questId}/advance` | Unconditional `ADVANCED` | **501** |
| `POST api/quest/{questId}/complete` | Unconditional `COMPLETED` | **501** |

`GET active` returned an empty list — unchanged.

## HummingbirdController.cs — blocked 501 ×4

| Endpoint | Before | Now |
|---|---|---|
| `POST api/hummingbird/trace` | Fabricated `HB-` id + `TRACING` + enabled flags | **501** `NOT_IMPLEMENTED` |
| `GET api/hummingbird/trace/{traceId}` | Fabricated 5-hop trace, `COMPLETED`, 42ms | **501** |
| `POST api/hummingbird/trace/deep` | Fabricated 5-level trace incl. "KoreChain anchored" | **501** |
| `POST api/hummingbird/trace/downstream` | Fabricated ABSA/PASA `DELIVERED`, ULL `SYNCED` | **501** |

`GET traces` returned an empty list — unchanged.

## GlobalMeshController.cs — blocked 501 ×4

| Endpoint | Before | Now |
|---|---|---|
| `GET api/globalmesh/dashboard` | Fabricated 4 regions/9 nodes, `meshHealth=GREEN` | **501** `NOT_IMPLEMENTED` |
| `POST api/globalmesh/region/register` | Fabricated `GMR-` id + `REGISTERED` | **501** |
| `POST api/globalmesh/broadcast` | Fabricated `GBC-` id, `regionsReached=4`, `DELIVERED` | **501** |
| `POST api/globalmesh/sync` | Fabricated `GSYNC-` id, `regionsSynced=4`, `SYNCHRONIZED` | **501** |

`GET routes` returned an empty list — unchanged.

## KoreTunnelController.cs — blocked 501 ×20

Every business endpoint returned `Simulated=true` payloads asserting terminal
settlement, ledger, liquidity-pool and compliance-verdict states (`COMPLETED`,
`COMMITTED`, `SYNCHRONIZED`, `RESOLVED`, `EXECUTED`, `IsCompliant=true`,
`ComplianceScore≈0.95`, `Status="COMPLIANT"`, fabricated IMAD-style channel
claims). No KoreTunnel engine is wired (constructor only has audit trail,
encryption, KoreId, lick, visibility). All twenty now return **501**
`NOT_IMPLEMENTED` with `missingDependency: KoreTunnel settlement / compliance
engine`. Health / readiness / metrics / cross-integration status / lick / uv /
gfo / orchestrator endpoints unchanged (helper endpoints, honestly
self-labelled).

Endpoints: `perpetual-settlement`, `quantum-atomic-proof-cascade`,
`swift-to-erc7689`, `usdc-to-fednow`, `visa-to-skrx`, `quantum-atomic-swap`,
`web3-vault-network`, `two-phase-commit`, `distributed-ledger-sync`,
`conflict-resolution`, `dynamic-liquidity-pool`, `rebalancing`, `stress-test`,
`fatf-x-compliance`, `basel-iv-compliance`, `multi-jurisdictional-compliance`,
`cbdc-bridge-compliance`, `payment-channel-status` (GET), `system-status` (GET),
`omniversal-manifest` (GET).

## Parallel10ExecutionController.cs / Parallel30ExecutionController.cs — blocked 501 ×11

Both controllers ran in-memory `SemaphoreSlim` loops that fabricated per-item
success (`LINKED`, `PAIRED`, `EXECUTED`+UETR, `SYNCED`, `COMPLETED` with all
four phases) and batch ids — no treasury-link, vault-pair, transfer, sync or
deployment backend exists. All batch endpoints now return **501**
`NOT_IMPLEMENTED`. Auth posture preserved (`[AllowAnonymous]` per-endpoint, no
class-level `[Authorize]` — unchanged). Health / readiness / metrics / lick /
uv / gfo / cross-integration / orchestrator unchanged.

- Parallel10 (`api/parallel10`): `treasury-link-batch`, `vault-pair-batch`,
  `transfer-batch`, `visibility-sync-batch`, `orchestrate-batch`,
  `deployment/batch` (fabricated `DEPLOYED`) = **6**
- Parallel30 (`api/parallel`): same five batch endpoints = **5**

## TreasuryCryptoController.cs — blocked 501 ×5

Full Citi-NY treasury USD→USDT TRC20 workflow fabricated: approval counts,
FedwireId/IMAD/OMAD/OrderId/WithdrawalId/TxId, fill amounts, confirmations,
and a complete fabricated audit pack (events, state transitions to
`SETTLED`/`CREDITED`/`COMPLETED`, named approvers). No intent store, approval
workflow, rail or withdrawal service is wired (audit-trail + visibility
broadcast only). All five endpoints now return **501** `NOT_IMPLEMENTED`.

| Endpoint | Before | Now |
|---|---|---|
| `POST api/v1/treasury/crypto/usd/intent` | `APPROVAL_PENDING` intent, no persistence | **501** |
| `POST …/{correlationId}/approve` | Unconditional `APPROVED`, `ApprovalCount=2` | **501** |
| `POST …/{correlationId}/execute` | `COMPLETED` + fabricated IMAD/OMAD/txId/21 confs | **501** |
| `GET …/{correlationId}` | Hard-coded `COMPLETED` sample record | **501** |
| `GET …/{correlationId}/audit` | Fabricated audit events/state transitions/approvals | **501** |

## BondsExtendedController.cs — mostly VERIFIED-REAL, 1 blocked

`issue`, `{bondId}/call`, `{bondId}/redeem`, `{bondId}/claim`, `GET {bondId}`,
`GET portfolio` persist to `FabricDbContext.BondRecords` (EF Core) with real
404s — verified-real, unchanged. Only fabricated surface:

| Endpoint | Before | Now |
|---|---|---|
| `POST api/bonds/{bondId}/coupon-payment` | Unconditional `PAID` + fabricated `CPMT-` id, no funds movement | **501** `NOT_IMPLEMENTED` |

## ApoController.cs — blocked 501 ×2

| Endpoint | Before | Now |
|---|---|---|
| `POST api/apo/finalize` | Fabricated `previousState="AVAILABLE"`→caller-chosen state, `coreStatus="POSTED"`, `koreStatus="ANCHORED"`, `locked=true` | **501** `NOT_IMPLEMENTED` |
| `GET api/apo/status/{transferId}` | Unconditional `SPENDABLE`/`POSTED`/`ANCHORED` | **501** `NOT_IMPLEMENTED` |

`[AllowAnonymous]` class attribute preserved.

## Verification

- `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors** (17 pre-existing
  MSB3277 Azure.Identity version-conflict warnings, unrelated — same count as W3).
- Counts: **83 endpoints** remediated across 15 files —
  - 501 blocked: PayLockX ×5, TreasuryBooking ×3, StablecoinApi ×6, Quest ×4,
    Hummingbird ×4, GlobalMesh ×4, KoreTunnel ×20, Parallel10 ×6,
    Parallel30 ×5, TreasuryCrypto ×5, BondsExtended ×1, Apo ×2 = **65**
  - Wired to real registered service (503 on unreachable): Token ×6,
    FlashLoan ×6, Kma ×6 = **18**
- Verified-real / already-honest left unchanged: BondsExtended DB-backed
  endpoints ×6; empty-list endpoints (PayLockX `locks`, Quest `active`,
  Hummingbird `traces`, GlobalMesh `routes`); all health/readiness/metrics/
  lick/uv/gfo/cross-integration/orchestrator helper endpoints.
- Notes for follow-up: `StablecoinApiController`'s removed DI dependency means
  the `KoreNet.API.Services.IStablecoinService` proxy class
  (`Services/Interfaces/IStablecoinService.cs`) is now dead code — a future
  wave could register it in `Program.cs` (out of scope here) and re-wire the
  endpoints. `TreasuryCryptoPurchaseController.cs` exposes a parallel
  `treasury/crypto/*` surface flagged in PAY-SURFACES (lines 1664+) — outside
  the W4 file list, flagged for the next wave.
