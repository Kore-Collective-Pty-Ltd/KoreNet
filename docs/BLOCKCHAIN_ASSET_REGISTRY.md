# Blockchain Asset Registry

This document consolidates the blockchain-side asset inventory from the current
workspace. It combines the production registry with the current token contract
definitions so the symbol, standard, decimals, and backing model are all in one
place.

## Token Registry

| Asset | Symbol | Standard | Decimals | Contract | Category | Peg / Backing / Meaning |
| --- | --- | --- | ---: | --- | --- | --- |
| KoreStable USD, legacy | KUSD | ERC-20 | 18 | KoreStable | Token | Legacy USD-pegged stablecoin registered in production |
| KoreStable v2 | KUSDv2 | ERC-20 | 6 | KoreStableV2 | Token | M1 reserve-backed transactional stablecoin |
| KoreGold Token | KGOLD | ERC-20 | 18 | GoldBackedToken | Token | LBMA gold-backed token |
| KoreSilver | KAG | ERC-20 | 18 | KoreSilver | Token | Silver-backed commodity token |
| KoreCoin | KORECOIN | ERC-20 | 18 | KoreCoin | Token | Governance and utility token, no external peg |
| KoreSovereign, legacy | KSOV | ERC-20 | 18 | KoreSovereignCoin | Token | Reserve-linked sovereign issuance token |
| KoreSovereign v2 | KSOVv2 | ERC-20 | 18 | KoreSovereignV2 | Token | M2 sovereign reserve token |
| PaymentMirror | PMIR | ERC-20 | 18 | PaymentMirrorToken | Token | On-chain mirror of off-chain payment tranches per UETR |
| Wrapped KoreBTC | wKBTC | ERC-20 | 18 | WrappedKoreBTC | Token | Wrapped bridge asset for KoreBTC |
| AFRI Coin | AFRI | ERC-20 | 18 | AFRIToken | Token | Pan-African ecosystem staking and governance token |
| FUX Token | FUX | ERC-20 | 18 | FUXToken | Token | Ecosystem token, no peg declared |
| HELP Token | HELP | ERC-20 | 18 | HELPToken | Token | Ecosystem token, no peg declared |
| KoreNet Master Wallet | KORE-MW | ERC-721 | - | MasterWallet | NFT | Wallet capacity and metadata NFT |
| KoreGateway Bill of Lading | KBOL | ERC-721 | - | BillOfLading | NFT | Tokenized trade document NFT |

## Pegging And Backing Map

| Asset | Backing / Peg / Pairing |
| --- | --- |
| KUSD | Explicitly registered as a USD-pegged stablecoin |
| KUSDv2 | Reserve-backed M1 token enforced by MonetaryLayerV2 against attested reserves |
| KSOV | Reserve-linked sovereign issuance by reserve bucket |
| KSOVv2 | M2 sovereign token in the two-layer monetary model |
| KGOLD | Backed by LBMA-certified physical gold reserves |
| KAG | Backed by silver custody batches |
| PMIR | Mirrors off-chain payment tranches 1:1 at the accounting layer, not a free-floating fiat peg |
| wKBTC | Wrapped representation of KoreBTC through bridge custody and minting |
| Private KoreDEX pairs | M0/KoreStable, M1/KoreStable, USDC/KoreStable, USDT/KoreStable, TRC20/KoreStable, BTC/KoreStable, KoreBTC/KoreStable |

## Contract Inventory

### Tokens And Asset Contracts

| Contract | Role |
| --- | --- |
| KoreStable | Legacy stablecoin |
| KoreStableV2 | Current M1 stablecoin |
| KoreSovereignCoin | Legacy reserve-linked sovereign token |
| KoreSovereignV2 | Current M2 sovereign token |
| KoreCoin | Governance and utility token |
| AFRIToken | Pan-African staking and governance token |
| GoldBackedToken | Gold-backed ERC-20 token |
| KoreSilver | Silver-backed ERC-20 token |
| FUXToken | Ecosystem token |
| HELPToken | Ecosystem token |
| PaymentMirrorToken | On-chain mirror token for payment tranches |
| WrappedKoreBTC | Wrapped KoreBTC bridge asset |
| WrappedAsset | Generic wrapped bridge asset |
| MasterWallet | Wallet capacity and metadata NFT |
| BillOfLading | Tokenized trade finance NFT |
| KoreBond | ERC-1155 bond instrument |
| KoreCard | Card and program instrument |
| KoreUBI | UBI distribution instrument |

### Monetary, Liquidity, And Settlement Contracts

| Contract | Role |
| --- | --- |
| MonetaryLayerV2 | Enforces reserve-backed M1 and M2 issuance and retirement |
| ReserveAttestationRegistry | Tracks attested reserves |
| DissolutionClaimRegistry | Tracks dissolution and retirement claim inputs |
| PrivateKoreLiquidityFactory | Factory for curated private liquidity pairs |
| PrivateKoreLiquidityPair | Whitelist-gated private AMM pair |
| KorePaymentMirror | Controller for PMIR mint and burn flows |
| SplitForwarder | Treasury, operations, and reserve split logic |
| CentralBankEscrowSystem | Central-bank escrow operations |
| KoreEscrow | ITT settlement escrow |
| OmniversalEscrow | Cross-chain, fiat, and CBDC escrow surface |

### Bridge, Banking, Sync, And Governance Contracts

| Contract | Role |
| --- | --- |
| EscrowVault | Origin-side custody for bridge flows |
| LockMintBridge | Lock-and-mint bridge contract |
| KoreBTCBridge | Federation bridge for KoreBTC |
| ABSANostroConnector | ABSA Ghana STP and Nostro connector |
| LedgerSynchronizationSystem | Banking ledger synchronization |
| KoreNetProofOfFundsRegistry | Proof-of-funds and AML/risk grading registry |
| RegulatoryRegistrationSystem | Licensing and regulatory registration |
| KoreVault | Quantum-resistant vault security |
| KoreNow | Performance layer |
| KoreNetIntegrated | Unified vault and performance interface |
| KoreChainNotary | Document anchoring |
| KoreDAO | DAO governance contract |
| KoreTimelock | Timelock controller |

## Current Primary Symbols

Use these as the current preferred symbols for active monetary and core assets:

| Asset | Preferred Symbol |
| --- | --- |
| KoreStable | KUSDv2 |
| Kore Coin | KORECOIN |
| KoreGold | KGOLD |
| KoreSilver | KAG |
| Kore Sovereign | KSOVv2 |
| Payment mirror token | PMIR |
| Wrapped KoreBTC | wKBTC |

## Important Naming Split

- `KUSD` is the legacy production-registered stablecoin symbol.
- `KUSDv2` is the current v2 monetary-layer stablecoin symbol in code.
- `KSOV` is the legacy sovereign token symbol.
- `KSOVv2` is the current v2 sovereign monetary token symbol.

## Source Anchors

- Production registry: [KoreNet.Blockchain/deployments/contract-registry.json](../KoreNet.Blockchain/deployments/contract-registry.json)
- Token contracts: [KoreNet.Blockchain/contracts](../KoreNet.Blockchain/contracts), [KoreNet.Blockchain/contracts_v2](../KoreNet.Blockchain/contracts_v2)
- Gold token source: [src/core/smartContracts/GoldBackedToken.sol](../src/core/smartContracts/GoldBackedToken.sol)