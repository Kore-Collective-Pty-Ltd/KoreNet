# Blockchain Asset Registry

This document consolidates the blockchain-side asset inventory from the current
workspace. It combines the baked deployment-orchestrator registry with repo
contract evidence so the symbol, standard, backing model, contract address, and
address provenance are in one place.

Naming convention used below:

- `Asset` is the human-facing asset name used consistently across this document.
- `Symbol` is the on-chain ticker emitted by the contract or the operator-facing
  native-coin label.
- `Contract` is the Solidity contract name or primary implementation name.
- `Contract Address` is the currently known deployed address when present.
- `Address Status` explains whether the address is production, a reference-only
  deployment artifact, unpublished, or intentionally absent because the asset is
  a native coin.

## Token Registry

| Asset | Symbol | Standard | Decimals | Contract | Contract Address | Address Status | Category | Peg / Backing / Meaning |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| KoreStable USD, legacy | KUSD | ERC-20 | 18 | KoreStable | `0x6738D1199059e19890eAf40Ac5e6934c8C3bfb30` | Production | Token | Legacy USD-pegged stablecoin registered in production |
| KoreStable v2 | KUSDv2 | ERC-20 | 6 | KoreStableV2 | `0x5FbDB2315678afecb367f032d93F642f64180aa3` | Hardhat reference | Token | M1 reserve-backed transactional stablecoin |
| KoreGold Token | KGOLD | ERC-20 | 18 | GoldBackedToken | `0x940613d2f1E2c62F251bE1A173564F8Defbc16Aa` | Production | Token | LBMA gold-backed token |
| KoreSilver | KAG | ERC-20 | 18 | KoreSilver | `0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9` | Hardhat reference | Token | Silver-backed commodity token |
| KoreCoin | KORECOIN | ERC-20 | 18 | KoreCoin | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | Hardhat reference | Token | Governance and utility token, no external peg |
| KoreSovereign, legacy | KSOV | ERC-20 | 18 | KoreSovereignCoin | `0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9` | Hardhat reference | Token | Reserve-linked sovereign issuance token |
| KoreSovereign v2 | KSOVv2 | ERC-20 | 6 | KoreSovereignV2 | `0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9` | Hardhat reference | Token | M2 sovereign reserve token |
| PaymentMirror Token | PMIR | ERC-20 | 18 | PaymentMirrorToken | `0x2279B7A0a67DB372996a5FaB50D91eAA73d2eBe6` | Hardhat reference | Token | On-chain mirror of off-chain payment tranches per UETR |
| Wrapped KoreBTC | wKBTC | ERC-20 | 8 | WrappedKoreBTC | `0xd912B7483A165B2165C80197bCcaBf1D3d14aE4c` | Production | Token | Wrapped bridge asset for KoreBTC |
| AFRI Coin | AFRI | ERC-20 | 18 | AFRIToken | `0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0` | Hardhat reference | Token | Pan-African ecosystem staking and governance token |
| FUX Token | FUX | ERC-20 | 18 | FUXToken | `0x5FbDB2315678afecb367f032d93F642f64180aa3` | Hardhat reference | Token | Ecosystem token, no peg declared |
| HELP Token | HELP | ERC-20 | 18 | HELPToken | `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707` | Hardhat reference | Token | Ecosystem token, no peg declared |
| KoreNet Master Wallet | KORE-MW | ERC-721 | - | MasterWallet | `0x41Ae9724C79103254EfBb76C940403d8228260f3` | Production | NFT | Wallet capacity and metadata NFT |
| KoreGateway Bill of Lading | KBOL | ERC-721 | - | BillOfLading | `0xBDCDd5f5D02c84cc3A10F399e95F8B2E8B5261d7` | Production | NFT | Tokenized trade document NFT |

## Coin Registry

| Asset | Symbol | Network | Type | Contract Address | Address Status | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| KoreBTC | KoreBTC | KoreBTC Mainnet | Native Coin | No smart-contract address | Native coin | KoreBTC is a sovereign mined UTXO coin, so its identity is defined by network and genesis artifacts rather than an ERC contract address |

## Pegging And Backing Map

| Asset | Backing / Peg / Pairing |
| --- | --- |
| KoreStable USD, legacy | Explicitly registered as a USD-pegged stablecoin |
| KoreStable v2 | Reserve-backed M1 token enforced by MonetaryLayerV2 against attested reserves |
| KoreSovereign, legacy | Reserve-linked sovereign issuance by reserve bucket |
| KoreSovereign v2 | M2 sovereign token in the two-layer monetary model |
| KoreGold Token | Backed by LBMA-certified physical gold reserves |
| KoreSilver | Backed by silver custody batches |
| PaymentMirror Token | Mirrors off-chain payment tranches 1:1 at the accounting layer, not a free-floating fiat peg |
| Wrapped KoreBTC | Wrapped representation of KoreBTC through bridge custody and minting |
| Private KoreDEX pairs | M0/KoreStable, M1/KoreStable, M2/KoreStable, M3/KoreStable, M4/KoreStable, USDC/KoreStable, USDT/KoreStable, TRC20/KoreStable, BTC/KoreStable, KoreBTC/KoreStable, XRP/KoreStable |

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
| PrivateKoreLiquidityFactory | Factory for curated private liquidity pairs, with a hardhat reference deployment at `0xA51c1fc2f0D1a1b8494Ed1FE312d7C3a78Ed91C0` |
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

## Latest Deployment Index

| Contract | Address | Address Status |
| --- | --- | --- |
| ABSANostroConnector | `0x32C93bcCAcB3023ec8FcaDb3a1bc37fFa5969911` | Production |
| AFRIToken | `0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0` | Hardhat reference |
| BillOfLading | `0xBDCDd5f5D02c84cc3A10F399e95F8B2E8B5261d7` | Production |
| CentralBankEscrowSystem | `0x9B59d935862F19ce0b15963AF9e2440869a2d1D7` | Production |
| DissolutionClaimRegistry | `0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0` | Hardhat reference |
| EscrowVault | `0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85` | Production |
| FUXToken | `0x5FbDB2315678afecb367f032d93F642f64180aa3` | Hardhat reference |
| GoldBackedToken | `0x940613d2f1E2c62F251bE1A173564F8Defbc16Aa` | Production |
| HELPToken | `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707` | Hardhat reference |
| KoreBond | `0x8A791620dd6260079BF849Dc5567aDC3F2FdC318` | Hardhat reference |
| KoreBTCBridge | `0x7b8AEA727C1c7C6525ADf452AD58aC3980aD9D81` | Production |
| KoreCard | `0xB7f8BC63BbcaD18155201308C8f3540b07f84F5e` | Hardhat reference |
| KoreChainNotary | `0x038969e7F6f4ffc45C23771c64E58f748F083eDb` | Production |
| KoreCoin | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | Hardhat reference |
| KoreDAO | `0x0DCd1Bf9A1b36cE34237eEaFef220932846BCD82` | Hardhat reference |
| KoreEscrow | `0xA016D1337976a81c75fDA1f47dCA5f1B448E8075` | Production |
| KoreNetIntegrated | `0x0fd0A2C4f19c921535B968647A4514C31226E74C` | Production |
| KoreNetProofOfFundsRegistry | `0xc6a7eE5c81137385F14A9B07aECD99Bf9B707221` | Production |
| KoreNow | `0x99EA27A5E2Bc6f5fbaB49861c8244dCb12e2e5F3` | Production |
| KorePaymentMirror | `0xa513E6E4b8f2a923D98304ec87F64353C4D5C853` | Hardhat reference |
| KoreSilver | `0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9` | Hardhat reference |
| KoreSovereignCoin | `0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9` | Hardhat reference |
| KoreSovereignV2 | `0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9` | Hardhat reference |
| KoreStable | `0x6738D1199059e19890eAf40Ac5e6934c8C3bfb30` | Production |
| KoreStableV2 | `0x5FbDB2315678afecb367f032d93F642f64180aa3` | Hardhat reference |
| KoreTimelock | `0xA51c1fc2f0D1a1b8494Ed1FE312d7C3a78Ed91C0` | Hardhat reference |
| KoreUBI | `0x610178dA211FEF7D417bC0e6FeD39F05609AD788` | Hardhat reference |
| KoreVault | `0xC232C9b118585B2F78B48281bd3eF14A397c8fFc` | Production |
| LedgerSynchronizationSystem | `0xB0e38532603ea70B1e276e12E655986dEDb10F3F` | Production |
| LockMintBridge | `0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e` | Production |
| MasterWallet | `0x41Ae9724C79103254EfBb76C940403d8228260f3` | Production |
| MonetaryLayerV2 | `0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9` | Hardhat reference |
| OmniversalEscrow | `0xe8e1FbC64758B00427779C9dD2df5ED36a4DB617` | Production |
| PaymentMirrorToken | `0x2279B7A0a67DB372996a5FaB50D91eAA73d2eBe6` | Hardhat reference |
| PrivateKoreLiquidityFactory | `0xA51c1fc2f0D1a1b8494Ed1FE312d7C3a78Ed91C0` | Hardhat reference |
| RegulatoryRegistrationSystem | `0xf5dA6EC8cefC368BC2D2bb215FD93c92c1e689F6` | Production |
| ReserveAttestationRegistry | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | Hardhat reference |
| SplitForwarder | `0xe246FF87c72C33f67D30715C7e84E4Be555D4696` | Production |
| WrappedKoreBTC | `0xd912B7483A165B2165C80197bCcaBf1D3d14aE4c` | Production |

## Current Primary Symbols

| Asset | Preferred Symbol |
| --- | --- |
| KoreStable v2 | KUSDv2 |
| KoreCoin | KORECOIN |
| KoreGold Token | KGOLD |
| KoreSilver | KAG |
| KoreSovereign v2 | KSOVv2 |
| PaymentMirror Token | PMIR |
| Wrapped KoreBTC | wKBTC |

## Important Naming Split

- `KUSD` is the legacy production-registered stablecoin symbol.
- `KUSDv2` is the current v2 monetary-layer stablecoin symbol in code.
- `KSOV` is the legacy sovereign token symbol.
- `KSOVv2` is the current v2 sovereign monetary token symbol.
- `KoreBTC` is the operator-facing native coin label and therefore does not have an ERC-style contract address.
- `KBTC` is the preset deployment symbol currently used by the deployment orchestrator for the KoreBTC chain launch template.

## Source Anchors

- Production registry: [KoreNet.Blockchain/deployments/contract-registry.json](../KoreNet.Blockchain/deployments/contract-registry.json)
- Production KoreChain deployment: [KoreNet.Blockchain/deployments/korechain_1777081425669.json](../KoreNet.Blockchain/deployments/korechain_1777081425669.json)
- Monetary layer reference deployment: [KoreNet.Blockchain/deployments/monetary-layer-v2-hardhat.json](../KoreNet.Blockchain/deployments/monetary-layer-v2-hardhat.json)
- Ecosystem reference deployment: [deployments/mainnet/hardhat-ecosystem.json](../deployments/mainnet/hardhat-ecosystem.json)
- Private KoreStable pairs reference deployment: [KoreNet.Blockchain/deployments/private-korestable-pairs-hardhat.json](../KoreNet.Blockchain/deployments/private-korestable-pairs-hardhat.json)
- KoreBTC bridge deployment: [KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json](../KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json)
- LockMint bridge deployment: [KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json](../KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json)
- External contracts deployment: [KoreNet.Blockchain/deployments/external-contracts-korechain.json](../KoreNet.Blockchain/deployments/external-contracts-korechain.json)
- Token contracts: [KoreNet.Blockchain/contracts](../KoreNet.Blockchain/contracts), [KoreNet.Blockchain/contracts_v2](../KoreNet.Blockchain/contracts_v2)
- Gold token source: [src/core/smartContracts/GoldBackedToken.sol](../src/core/smartContracts/GoldBackedToken.sol)
