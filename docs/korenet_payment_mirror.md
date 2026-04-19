# KorePaymentMirror — Digital-Twin Token for Outgoing KoreNet Payments

> Version: v1 · Chain target: KoreChain mainnet 7777 · Underlying: `KoreStable` (ERC-20).

## Purpose

Every outgoing KoreNet payment of amount `X` is mirrored on-chain as `X` fungible tokens
minted to the customer the moment the payment is emitted. The customer can transfer,
spend, or swap those tokens (including for USDT / USDC) immediately, **regardless of how
long the receiving bank takes to settle**. When the destination tombstone becomes usable,
the customer can redeem by burning tokens 1:1 for fiat. Any tokens the customer spends or
swaps on-chain are routed through a venue (CryptoHost → KoreExchange → private Uniswap;
OKX brokered via BENJIIP), captured as USDT/USDC by KoreNet treasury, and allocated to
BENJI (Franklin Templeton tokenized money market fund), custody-mirrored at Standard
Chartered.

Rail/bank-agnostic. Works whether ABSA, Capitec, FNB, HSBC, Citi, Investec, or any other
institution is the bank leg.

## Invariants

**Per-UETR supply invariant (fail-closed):**
```
outstandingTokens(UETR)
  + fiatRedeemedByCustomer(UETR)
  + proceedsCapturedToTreasury(UETR)
  == mintedAmount(UETR)
  == paymentAmount(UETR)
```

**Per-UETR collateral invariant (fail-closed):**
```
tombstoneFiatReserved(UETR) + infinityCreditDrawn(UETR) + benjiOffsetNAV(UETR)
  >= outstandingTokens(UETR)
```

Both invariants are enforced on every state transition in the `KorePaymentMirror`
contract and echoed in the .NET orchestrator. Any breach pauses the affected tranche and
emits `InvariantBreach`.

## Architecture

```
 KoreNet emits payment (MT103 / PACS.008 / MT202 / SAMOS RTGS / …)
         │
         ▼
 KMA.AddressRegistry.ResolveMirrorRecipient(destinationBankAccount)
   └── if vault-paired wallet exists → mint to vault-paired wallet
       else                           → mint to customer's KMA default wallet
         │
         ▼
 KorePaymentMirror.mintForPayment(uetr, recipient, X, railRef, lickSig)
         │
         ├── KoreStable.mint(recipient, X)     ← mirror token (instant spendability)
         └── MasterWallet.mintReceipt(uetr, …) ← ERC-721 receipt for KIP evidence
         │
         ▼
 KMA.MoneyVisibilityService unified view:
   • token balance (on-chain)
   • destination-bank fiat balance (off-chain)
   • tombstone state (pre/post-settlement)
   • Infinity credit headroom
   • BENJI MMF offset NAV

 ┌─── Customer redeems fiat at destination bank
 │    recordSettlement(uetr)        ← on APO AVAILABLE→SPENDABLE (PASA node-desk crossed)
 │    redeemForFiat(uetr, amount, lickSig)
 │      • burn amount tokens
 │      • release amount fiat from tombstone to customer's own bank account
 │      • if tombstone unfunded / pre-settlement: FlashLoan.Module TTL bridge
 │        (15 min default) pulls USDT via CryptoHost, collateralised by
 │        Citibank Infinity credit-line (new config key). Bridge repays when
 │        tombstone settles; auto-unwind on TTL expiry.
 │
 ├─── Customer swaps tokens → CryptoHost venue router
 │    Preference: CryptoHost private pool → KoreExchange → private Uniswap v2 pair
 │    OKX off-ramp brokered via BENJIIP (off-chain workflow)
 │      • customer gets USDT / USDC
 │      • pool/venue absorbs mirror tokens (burn-via-sell)
 │      • proceeds swept: BenjiipProceedsSweeper → BENJI (Franklin Templeton
 │        tokenized US MMF), custody-mirrored at Standard Chartered
 │      • equivalent fiat in tombstone released to KoreNet treasury
 │
 └─── Peg / AMM maintenance
      FlashMint.Module zero-collateral flash-mint (cap 10% of mirror supply per
      block, configurable) for in-tx arb against the CryptoHost pool; must repay
      within the same tx (EIP-3156 semantics).
```

## Contract surface

### `KoreNet.Blockchain/contracts/KorePaymentMirror.sol`

```solidity
struct Tranche {
    bytes32 uetr;
    address customer;
    address asset;          // KoreStable | KGOLD
    uint256 mintedAmount;
    uint256 outstanding;
    uint256 fiatRedeemed;
    uint256 proceedsCaptured;
    uint64  mintedAt;
    uint64  settledAt;
    Status  status;         // Active | Settled | Redeemed | Closed | Paused
    bytes32 railRef;
    bytes32 lickSigHash;
    address destinationVault;  // KMA-resolved recipient (vault-paired or KMA default)
}

function mintForPayment(bytes32 uetr, address customer, address asset,
                        uint256 amount, bytes32 railRef, bytes calldata lickSig,
                        address destinationVault) external onlyOrchestrator;
function recordSettlement(bytes32 uetr, uint64 settledAt, bytes calldata lickSig) external onlyOrchestrator;
function redeemForFiat(bytes32 uetr, uint256 amount, bytes calldata lickSig) external onlyOrchestrator;
function recordProceedsCaptured(bytes32 uetr, uint256 amount, address proceedsAsset,
                                 uint256 usdcAmount) external onlyOrchestrator;
function closeTranche(bytes32 uetr) external onlyOrchestrator;
function pauseTranche(bytes32 uetr, string calldata reason) external onlyOrchestrator;

event TrancheMinted(bytes32 indexed uetr, address indexed customer, address indexed asset,
                    uint256 amount, bytes32 railRef, address destinationVault);
event TrancheSettled(bytes32 indexed uetr, uint64 settledAt);
event TrancheRedeemed(bytes32 indexed uetr, uint256 amount, uint256 remaining);
event ProceedsCaptured(bytes32 indexed uetr, uint256 tokenAmount, address proceedsAsset,
                       uint256 usdcAmount);
event TrancheClosed(bytes32 indexed uetr);
event InvariantBreach(bytes32 indexed uetr, string reason);
```

Holds `MINTER` + `BURNER` role on `KoreStable` (granted by treasury). Ownable; orchestrator
(off-chain .NET service, LICK-signed) is the sole caller of state-mutating functions.

## .NET wiring — `KorePaymentMirror.Module`

Self-contained module that orchestrates the flow and exposes REST + gRPC. Integrates with
existing modules **through narrow client interfaces**, not by modifying them:

| Interface                      | Target module / service                         | Purpose |
|--------------------------------|--------------------------------------------------|---------|
| `IKmaResolverClient`           | `KMA.Module` · `IKMAService` / `KMAAddressRegistryService` | resolve destination bank account → on-chain recipient |
| `IKoreStableClient`            | `KoreNet.Blockchain` (Nethereum)                 | mint/burn on KoreStable |
| `IKorePaymentMirrorChainClient`| `KoreNet.Blockchain` (Nethereum)                 | call `KorePaymentMirror.sol` |
| `ICryptoHostVenueRouter`       | `CryptoHostService.Module`                       | burn-via-sell routing |
| `IBenjiipProceedsSweeper`      | (new, in this module)                            | USDT/USDC → BENJI MMF via Franklin Templeton |
| `IStandardCharteredCollateralMirrorReporter` | (new, in this module)              | report BENJI collateral mirror state |
| `IFlashLoanClient`             | `FlashLoan.Module`                               | TTL-bounded bridge liquidity |
| `IFlashMintClient`             | `FlashMint.Module`                               | peg-maintenance flash mint |
| `ICitibankInfinityCreditClient`| `KORS.GoLive.Module` (existing handles)          | backstop credit line for tombstone gap |
| `IRailEgressSubscriber`        | `RailSync.Module` (future PR)                    | egress trigger |
| `IApoStateSubscriber`          | `Common.Fabric.Services.APOStateService` (future PR) | AVAILABLE→SPENDABLE trigger |
| `IBlockchainMonitorSubscriber` | `BlockchainMonitor.Module` (future PR)           | on-chain burn events |
| `IMasterWalletReceiptClient`   | `KoreNet.Blockchain` (MasterWallet contract)    | mint per-UETR receipt NFT |
| `IKipEvidencePackPublisher`    | existing KIP generator                           | publish mirror events into KIP pack |

All mutating calls are **LICK-signed (HMAC-SHA256)** via `KoreNet.Tools.LickSigner`.
Per org policy, internal operations use auto-approval flags. Failures fail-closed and
emit Sentinel events.

## Config (appsettings.json)

```jsonc
{
  "KorePaymentMirror": {
    "Chain": "korechain",
    "ChainId": 7777,
    "RpcUrl": "${KORECHAIN_RPC_URL}",
    "ContractAddress": "${KOREPAYMENTMIRROR_ADDRESS}",
    "KoreStableAddress": "${KORESTABLE_ADDRESS}",
    "MasterWalletReceiptAddress": "${MASTERWALLET_RECEIPT_ADDRESS}",
    "OrchestratorPrivateKey": "${KOREPAYMENTMIRROR_ORCHESTRATOR_KEY}",

    "Kma": { "BaseUrl": "http://kma-module/", "DefaultWalletFallback": true },
    "CryptoHost": { "BaseUrl": "http://cryptohost-service/", "VenuePriority": ["CryptoHost", "KoreExchange", "UniswapPrivate"] },
    "Benjiip": {
      "Enabled": true,
      "BenjiTokenAddress": "${BENJI_TOKEN_ADDRESS}",
      "FranklinTempletonEndpoint": "${FT_BENJI_ENDPOINT}",
      "StandardCharteredCustodyAccount": "${SC_BENJI_CUSTODY}",
      "ProceedsSplit": { "Benjii": 1.0, "TradingDesk": 0.0 }
    },
    "FlashLoan": { "BaseUrl": "http://flashloan-module/", "DefaultTtlSeconds": 900 },
    "FlashMint": { "BaseUrl": "http://flashmint-module/", "PerBlockCapBps": 1000 },
    "CitibankInfinityCreditLine": {
      "AccountId": "${CITI_INFINITY_ACCOUNT_ID}",
      "MaxDrawUsd": 0,
      "Enabled": true
    },
    "Sentinel": { "EnforcementMode": "ENFORCE" }
  }
}
```

## v1 Deliverables (this PR)

1. `docs/korenet_payment_mirror.md` — this document.
2. `KoreNet.Blockchain/contracts/KorePaymentMirror.sol` — contract.
3. `KoreNet.Blockchain/test/KorePaymentMirror.test.js` — hardhat tests covering mint,
   settle, redeem, proceeds capture, invariant breach, pause, close.
4. `KoreNet.Blockchain/scripts/deploy-kore-payment-mirror.js` — deploy script that also
   grants `authorizedMinters[KorePaymentMirror] = true` on an existing `KoreStable`.
5. `KorePaymentMirror.Module/` — new .NET module with orchestrator, narrow client
   interfaces, controllers, config, and health endpoints.
6. `KoreNet.Solution.sln` addition so the module is part of the solution build.

## v2 Follow-ups (separate PRs)

- Wire `RailSync.Module` egress emitter → `mintForPayment` publisher.
- Wire `Common.Fabric.Services.APOStateService` SPENDABLE transition → `recordSettlement`.
- Wire `BlockchainMonitor.Module` burn listener → `recordProceedsCaptured`.
- Implement CryptoHost venue router against live OKX off-ramp (via BENJIIP).
- Implement Standard Chartered collateral-mirror reporter against live SC API.
- Wire Helm chart `charts/korepaymentmirror` and AKS deployment.
- KGOLD support flag (v2 token coverage).
- Polygon cross-chain mirror (v2 chain coverage).

## Security notes

- Orchestrator key lives in Azure Key Vault; signed calls pass through the LICK signer.
- Contract paths: all mutating entry-points gated by `onlyOrchestrator` and pausable.
- Re-entrancy: underlying `KoreStable` is already re-entrancy-guarded; mirror calls are
  ordered `check → effect → interact`.
- Front-running: `mintForPayment(uetr, …)` idempotent on `uetr` (re-submits reject).
- TTL on flash-loans enforced on-chain (EIP-3156) and off-chain in the orchestrator.
- Fail-closed: any invariant breach pauses the tranche and emits `InvariantBreach`.
