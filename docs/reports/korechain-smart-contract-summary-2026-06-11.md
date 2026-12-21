# KoreNet Smart Contract Summary (2026-06-11)

## Scope

This document summarizes the current blockchain deployment state for KoreNet using:

- `KoreNet.Blockchain/deployments/korechain-production-20260611.json`
- `KoreNet.Blockchain/deployments/contract-registry.json`
- `KoreNet.Blockchain/deployments/monetary-layer-v2-korechain-20260501_171246.json`
- `KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json`
- `KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json`
- `KoreNet.Blockchain/deployments/koresafe-production-wallet-alpha.json`

---

## Network Summary

- **Primary network:** `korechain-production`
- **Chain ID:** `7777`
- **RPC:** `https://rpc.korenet.cloud`
- **Explorer:** `https://explorer.korenet.cloud`
- **KoreBTC rail endpoint:** `https://btc-rpc.korenet.cloud`
- **KoreBTC namespace:** `korebtc`

---

## Monetary Layer Summary

### Current production snapshot (`korechain-production-20260611.json`)

- **Monetary layer contract:** `0x0165878A594ca255338adfa4d48449f69242Eb8F`
- **M1 token (KUSDv2):** `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512`
- **Sovereign token (KSOVv2):** `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707`
- **Reserve ratio:** `10000 bps`
- **Policy mode:** `SOVEREIGN-AUTONOMOUS`
- **M1 circulating:** `1,020,000.0` (policy section)
- **M1 total minted:** `1,010,000.0` (policy section)
- **M1 total burned:** `0.0`

### Earlier monetary artifact (`monetary-layer-v2-korechain-20260501_171246.json`)

- **MonetaryLayerV2:** `0x95401dc811bb5740090279Ba06cfA8fcF6113778`
- **KoreStableV2:** `0x851356ae760d987E095750cCeb3bC6014560891C`
- **KoreSovereignV2:** `0xf5059a5D33d5853360D16C683c16e67980206f36`

> Note: There are multiple snapshots with differing contract addresses. Treat `korechain-production-20260611.json` as the latest operational snapshot unless and until registries are normalized.

---

## Coins & Tokens (Latest Snapshot)

From `korechain-production-20260611.json` and `koresafe-production-wallet-alpha.json`.

| Symbol | Address | Type | Decimals | Supply / Minted |
| --- | --- | --- | ---: | ---: |
| KUSDv2 | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | M1 Stablecoin | 6 | 1,020,000 |
| KUSD | `0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1` | V1 Stablecoin | 6 | 1,010,000 |
| KSOVv2 | `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707` | Sovereign Governance | 18 | 10,000 |
| wKBTC | `pending-redeploy` (snapshot token table) | Wrapped KoreBTC | 8 | 6,250 |
| KORE-ETH | native | Gas token | n/a | n/a |
| KBOND | `0x809d550fca64d94Bd9F66E60752A544199cfAC3D` | Ecosystem token | 6 | 10,000 |
| KUBI | `0x1291Be112d480055DaFd8a610b7d1e203891C274` | Ecosystem token | 18 | 10,000 |
| KCARD | `0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575` | Ecosystem token | 6 | 10,000 |
| KORE | `0x82e01223d51Eb87e16A03E24687EDF0F294da6f1` | Ecosystem token | 18 | 10,000 |
| KSILVER | `0x7969c5eD335650692Bc04293B07F5BF2e7A673C0` | Ecosystem token | 8 | 10,000 |
| KSOV | `0xc351628EB244ec633d5f21fBD6621e1a683B1181` | Ecosystem token | 18 | 10,000 |
| KMIRROR | `0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc` | Ecosystem token | 6 | 10,000 |
| KDAO | `0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07` | Ecosystem token | 18 | 10,000 |
| KGOLD | `0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d` | Ecosystem token | 8 | 10,000 |
| KTLOCK | `0x04C89607413713Ec9775E14b954286519d836FEf` | Ecosystem token | 18 | 10,000 |
| DC | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | Digital Quote Currency | 6 | Uses KUSDv2 contract |

---

## Smart Contract Inventory (Registered)

From `contract-registry.json` (`contracts` object).

### Core + Financial Contracts

- `KoreStable` → `0x6738D1199059e19890eAf40Ac5e6934c8C3bfb30`
- `KoreStableV2` → `0x851356ae760d987E095750cCeb3bC6014560891C`
- `KoreSovereignV2` → `0xf5059a5D33d5853360D16C683c16e67980206f36`
- `MonetaryLayerV2` → `0x95401dc811bb5740090279Ba06cfA8fcF6113778`
- `SplitForwarder` → `0xe246FF87c72C33f67D30715C7e84E4Be555D4696`
- `MasterWallet` → `0x41Ae9724C79103254EfBb76C940403d8228260f3`
- `KoreNetIntegrated` → `0x0fd0A2C4f19c921535B968647A4514C31226E74C`

### Security / Vault / Performance

- `KoreVault` → `0xC232C9b118585B2F78B48281bd3eF14A397c8fFc`
- `KoreNow` → `0x99EA27A5E2Bc6f5fbaB49861c8244dCb12e2e5F3`

### Escrow / Regulatory / Synchronization

- `CentralBankEscrowSystem` → `0x9B59d935862F19ce0b15963AF9e2440869a2d1D7`
- `KoreNetProofOfFundsRegistry` → `0xc6a7eE5c81137385F14A9B07aECD99Bf9B707221`
- `RegulatoryRegistrationSystem` → `0xf5dA6EC8cefC368BC2D2bb215FD93c92c1e689F6`
- `LedgerSynchronizationSystem` → `0xB0e38532603ea70B1e276e12E655986dEDb10F3F`
- `KoreEscrow` → `0xA016D1337976a81c75fDA1f47dCA5f1B448E8075`
- `KoreChainNotary` → `0x038969e7F6f4ffc45C23771c64E58f748F083eDb`
- `OmniversalEscrow` → `0xe8e1FbC64758B00427779C9dD2df5ED36a4DB617`

### Trade / Commodity / Connector

- `GoldBackedToken` → `0x940613d2f1E2c62F251bE1A173564F8Defbc16Aa`
- `BillOfLading` → `0xBDCDd5f5D02c84cc3A10F399e95F8B2E8B5261d7`
- `ABSANostroConnector` → `0x32C93bcCAcB3023ec8FcaDb3a1bc37fFa5969911`

### Payment Mirror + Liquidity Factory

- `PaymentMirrorToken` → `0x2279B7A0a67DB372996a5FaB50D91eAA73d2eBe6` *(Hardhat reference)*
- `PrivateKoreLiquidityFactory` → `0xA51c1fc2f0D1a1b8494Ed1FE312d7C3a78Ed91C0` *(Hardhat reference)*
- `PrivateKoreLiquidityPair` → `null` (template / per-pair deployment)

### Additional Registered Contracts (Mixed refs)

- `ReserveAttestationRegistry` → `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` *(Hardhat reference)*
- `DissolutionClaimRegistry` → `0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0` *(Hardhat reference)*
- `KoreCoin` → `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` *(Hardhat reference)*
- `KoreSilver` → `0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9` *(Hardhat reference)*
- `KoreSovereignCoin` → `0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9` *(Hardhat reference)*
- `KorePaymentMirror` → `0xa513E6E4b8f2a923D98304ec87F64353C4D5C853` *(Hardhat reference)*
- `AFRIToken` → `0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0` *(Hardhat reference)*
- `FUXToken` → `0x5FbDB2315678afecb367f032d93F642f64180aa3` *(Hardhat reference)*
- `HELPToken` → `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707` *(Hardhat reference)*
- `KoreBond` → `0x8A791620dd6260079BF849Dc5567aDC3F2FdC318` *(Hardhat reference)*
- `KoreUBI` → `0x610178dA211FEF7D417bC0e6FeD39F05609AD788` *(Hardhat reference)*
- `KoreCard` → `0xB7f8BC63BbcaD18155201308C8f3540b07f84F5e` *(Hardhat reference)*
- `KoreTimelock` → `0xA51c1fc2f0D1a1b8494Ed1FE312d7C3a78Ed91C0` *(Hardhat reference)*
- `KoreDAO` → `0x0DCd1Bf9A1b36cE34237eEaFef220932846BCD82` *(Hardhat reference)*
- `WrappedKoreBTC` → `0xd912B7483A165B2165C80197bCcaBf1D3d14aE4c`
- `KoreBTCBridge` → `0x7b8AEA727C1c7C6525ADf452AD58aC3980aD9D81`
- `EscrowVault` → `0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85`
- `LockMintBridge` → `0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e`
- `WrappedAsset` → `null`

---

## Bridge Contracts (KoreBTC + Lock/Mint)

### `korebtc-bridge-korechain.json`

- `WrappedKoreBTC` → `0xd912B7483A165B2165C80197bCcaBf1D3d14aE4c`
- `KoreBTCBridge` → `0x7b8AEA727C1c7C6525ADf452AD58aC3980aD9D81`

### `lockmint-bridge-korechain.json`

- `EscrowVault` → `0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85`
- `LockMintBridge` → `0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e`

---

## Known Inconsistencies To Resolve

1. **Multiple address versions** exist across snapshots for key contracts (`KoreStableV2`, `KoreSovereignV2`, `MonetaryLayerV2`).
2. `korechain-production-20260611.json` marks `wKBTC` as `pending-redeploy`, while other artifacts point to concrete addresses.
3. `contract-registry.json` mixes production and hardhat-reference addresses in one file.

---

## Recommended Canonical Rule

For operations, use this order of precedence:

1. `korechain-production-20260611.json` (latest production snapshot)
2. Bridge-specific deployment files (`korebtc-bridge-korechain.json`, `lockmint-bridge-korechain.json`)
3. `contract-registry.json` for supplementary metadata and historical references
