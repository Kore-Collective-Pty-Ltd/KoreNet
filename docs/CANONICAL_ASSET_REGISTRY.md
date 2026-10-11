# Canonical Asset Registry — KoreChain

**Generated:** 2026-10-10
**Purpose:** Reconciles duplicate/conflicting contract addresses across the
repo's deployment artifacts into a single canonical list.

## Reconciliation rule

Where artifacts conflict, the **newest production evidence wins**:

1. `KoreNet.Blockchain/deployments/korechain-production-20260611.json` +
   `COIN_TOTALS.md` (June 2026 production deployment + mint-uplift report)
2. `KoreNet.Blockchain/deployments/contract-registry.json` (April 2026,
   sourced from `korechain_1777081425669.json`)
3. `DeploymentOrchestrator.Module/Presets/asset-registry-reference.json` and
   hardhat deployment packs (chain 1337) — **reference-only**, never canonical.

Many "registered" entries carry recycled Hardhat default addresses
(`0x5FbD…80aa3`, `0xe7f1…0512`, `0xCf7E…0Fc9`, etc.). These are deterministic
first-deployer addresses from local Hardhat runs — treat them as reference
placeholders, not distinct production deployments.

## Networks

| Network | Chain ID | Status |
| --- | --- | --- |
| KoreChain Mainnet | 7777 | Production — all token contracts live here |
| KoreChain Testnet | 7778 | Registered, RPC only, no token evidence |
| KoreBTC Mainnet | — (UTXO) | Production — native coin, no contracts |
| Ethereum / Polygon / BSC / Arbitrum / Optimism / Base / Avalanche / Tron | 1 / 137 / 56 / 42161 / 10 / 8453 / 43114 / 728126428 | Registered + enabled in `deployments/mainnet-networks.json`; no per-chain deployment evidence yet |
| Hardhat reference | 1337 | Local reference only |

## Tokens — canonical (KoreChain-7777)

All pairs quote against DC (KUSDv2). Supplies below are **on-chain verified**
(`eth_call` `totalSupply()` against the production Besu node, 2026-10-11);
figures in parentheses are the June-2026 document values where they differ.

| Symbol | Canonical address | Decimals | Supply (on-chain, 2026-10-11) | Conflicting addresses |
| --- | --- | --- | --- | --- |
| KUSDv2 / DC | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | 6 | 2,000,001,005,020,000 (doc: ~2,000,000,001,020,000) | `0x851356ae760d987E095750cCeb3bC6014560891C` (May-01 — **no code on-chain**); `0x5FbD…80aa3` (hardhat) |
| KUSD | `0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1` | 6 | 1,010,000 | `0x6738D1199059e19890eAf40Ac5e6934c8C3bfb30` — **resolved: no code on-chain**, not a live fork |
| KSOVv2 | `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707` | 6 | **0** — deployed, never minted (doc claimed 10,000 @ 18 dec) | `0xf5059a5D33d5853360D16C683c16e67980206f36` — **resolved: deployed as `AFRI` (18 dec, 10,000 supply), not KSOVv2**; `0xCf7E…0Fc9` (hardhat) |
| KORE | `0x82e01223d51Eb87e16A03E24687EDF0F294da6f1` | 18 | 100,010,000 (mint capped) | — |
| KSOV | `0xc351628EB244ec633d5f21fBD6621e1a683B1181` | 18 | 100,010,000 (mint capped) | `0xDc64…cF6C9` (hardhat KoreSovereignCoin) |
| wKBTC | `0x922D6956C99E12DFeB3224DEA977D0939758A1Fe` | 8 | 1,000,000 sats (0.01 BTC) | `0xd912B7483A165B2165C80197bCcaBf1D3d14aE4c` — **resolved: no code on-chain** |
| KGOLD | `0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d` | 8 | 18,000 (doc: 14,000) | `0x940613d2f1E2c62F251bE1A173564F8Defbc16Aa` — **resolved: no code on-chain** |
| KSILVER | `0x7969c5eD335650692Bc04293B07F5BF2e7A673C0` | 8 | 810,000 (doc: 410,000) | `0xCf7E…0Fc9` (hardhat KoreSilver) |
| KBOND | `0x809d550fca64d94Bd9F66E60752A544199cfAC3D` | 6 | 210,000 (doc: 110,000) | `0x8A79…C318` (hardhat KoreBond) |
| KCARD | `0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575` | 6 | 20,010,000 (doc: 10,010,000) | `0xB7f8…4F5e` (hardhat KoreCard) |
| KDAO | `0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07` | 18 | 4,010,000 (doc: 2,010,000) | `0x0DCd…CD82` (hardhat KoreDAO) |
| KTLOCK | `0x04C89607413713Ec9775E14b954286519d836FEf` | 18 | 40,010,000 (doc: 20,010,000) | `0xA51c…91C0` (hardhat KoreTimelock) |
| KUBI | `0x1291Be112d480055DaFd8a610b7d1e203891C274` | 18 | 1,000,000,000 (at target) | `0x6101…D788` (hardhat KoreUBI) |
| KMIRROR | `0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc` | 6 | 1,000,000,000 (at target) | — |
| PMIR | `0x2279B7A0a67DB372996a5FaB50D91eAA73d2eBe6` | — | bytecode deployed; no ERC-20 surface (PaymentMirror, per-UETR) | shared address with `KoreNetIntegrated` — same contract code serves both registry entries |
| KORE-ETH | native gas token | 18 | — | — |

## Coins

| Coin | Network | Type | Notes |
| --- | --- | --- | --- |
| KoreBTC | KoreBTC Mainnet | Native UTXO coin | No contract address — miner-issued; wrapped as wKBTC via KoreBTCBridge federation |

## NFTs / instruments

| Symbol | Canonical | On-chain (2026-10-11) |
| --- | --- | --- |
| KORE-MW (ERC-721) | `0x41Ae9724C79103254EfBb76C940403d8228260f3` | **no code** — not deployed on current production chain |
| KBOL (ERC-721) | `0xBDCDd5f5D02c84cc3A10F399e95F8B2E8B5261d7` | **no code** — not deployed on current production chain |

## Infrastructure contracts

| Contract | Canonical (June 2026) | On-chain (2026-10-11) | Earlier registry address (Apr 2026) |
| --- | --- | --- | --- |
| MonetaryLayerV2 | `0x0165878A594ca255338adfa4d48449f69242Eb8F` | deployed | `0x95401dc811bb5740090279Ba06cfA8fcF6113778` — no code |
| KoreBTCBridge | `0x9A676e781A523b5d0C0e43731313A708CB607508` | deployed | `0x7b8AEA727C1c7C6525ADf452AD58aC3980aD9D81` — no code |
| LockMintBridge | `0x0B306BF915C4d645ff596e518fAf3F9669b97016` | deployed | `0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e` — no code |
| SplitForwarder | `0x8A791620dd6260079BF849Dc5567aDC3F2FdC318` | deployed | `0xe246FF87c72C33f67D30715C7e84E4Be555D4696` — no code |
| CentralBankEscrowSystem | `0x610178dA211FEF7D417bC0e6FeD39F05609AD788` | deployed | `0x9B59d935862F19ce0b15963AF9e2440869a2d1D7` — no code |
| KoreNetProofOfFundsRegistry | `0xB7f8BC63BbcaD18155201308C8f3540b07f84F5e` | deployed | `0xc6a7eE5c81137385F14A9B07aECD99Bf9B707221` — no code |
| RegulatoryRegistrationSystem | `0xA51c1fc2f0D1a1b8494Ed1FE312d7C3a78Ed91C0` | deployed | `0xf5dA6EC8cefC368BC2D2bb215FD93c92c1e689F6` — no code |
| LedgerSynchronizationSystem | `0x0DCd1Bf9A1b36cE34237eEaFef220932846BCD82` | deployed | `0xB0e38532603ea70B1e276e12E655986dEDb10F3F` — no code |
| KoreNetIntegrated | `0x2279B7A0a67DB372996a5FaB50D91eAA73d2eBe6` | deployed (same address as PMIR) | `0x0fd0A2C4f19c921535B968647A4514C31226E74C` — no code |
| KoreEscrow | `0xA016D1337976a81c75fDA1f47dCA5f1B448E8075` | **no code** | uncontested |
| OmniversalEscrow | `0xe8e1FbC64758B00427779C9dD2df5ED36a4DB617` | **no code** | uncontested |
| KoreVault | `0xC232C9b118585B2F78B48281bd3eF14A397c8fFc` | **no code** | uncontested |
| KoreNow | `0x99EA27A5E2Bc6f5fbaB49861c8244dCb12e2e5F3` | **no code** | uncontested |
| KoreChainNotary | `0x038969e7F6f4ffc45C23771c64E58f748F083eDb` | **no code** | uncontested |
| ABSANostroConnector | `0x32C93bcCAcB3023ec8FcaDb3a1bc37fFa5969911` | **no code** | uncontested |
| EscrowVault | `0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85` | **no code** | uncontested |

## On-chain verification method (2026-10-11)

Verified via `eth_getCode` + `eth_call` (`symbol`/`decimals`/`totalSupply`)
against the production Besu node `korenet/korechain-besu-0` (chain 7777,
block ~934,576, running since 2026-10-01).

> **Endpoint caveat:** `https://rpc.korenet.cloud` currently fronts a
> **parallel fresh chain** in the `korechain-mainnet` namespace (Besu
> validators created ~2026-09-26, ~1,000 blocks) — not the production
> state above. Queries against the public RPC will report these contracts
> as missing. The production chain state lives on `korechain-besu-0` in
> the `korenet` namespace; whether the public RPC should point there is an
> open routing question.

## Liquidity

- **Pair matrix:** all 14 tokens registered against DC on KoreExchange and
  KoreDEX private pair matrix (`dcPairings` in the June production pack,
  `supportedPairs`/`privatePairs` in `contract-registry.json`).
- **Seeded private pairs (hardhat reference only):** 11 pairs — M0/M1/M2/M3/M4,
  USDC, USDT, TRC20, XRP at 1:1 (1,000,000 base + 1,000,000 DC each); BTC and
  KoreBTC at 10,000:1 (100 base + 1,000,000 DC each). See
  `private-korestable-pairs-hardhat.json`.
- **Live liquidity:** read at runtime by `src/Liquidity.Oracle`
  (`GET /liquidity/snapshot`) across nets EVM/NOSTRO/BRIDGE/L2 and assets
  USD/ZAR/EUR/KBTC/USDT via Nostro/EvmWallet/Bridge/MintCap/KbtcReserve
  adapters; persisted in the `LiquiditySourceRegistries` table. No static
  seed values are checked in.

## Source anchors

- `KoreNet.Blockchain/deployments/korechain-production-20260611.json`
- `COIN_TOTALS.md`
- `KoreNet.Blockchain/deployments/contract-registry.json`
- `DeploymentOrchestrator.Module/Presets/asset-registry-reference.json`
- `deployments/mainnet/hardhat-ecosystem.json`
- `KoreNet.Blockchain/deployments/private-korestable-pairs-hardhat.json`
- `deployments/mainnet-networks.json`
- `docs/BLOCKCHAIN_ASSET_REGISTRY.md`
