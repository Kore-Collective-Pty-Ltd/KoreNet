# CoinGecko Listing Application — KUSDv2 (KoreStable V2)

**Form:** https://www.coingecko.com/en/coins/new
**Status:** DRAFT — submit once 100M USDT two-sided mint executes (txIds 13–15, needs 2nd multisig owner + USDT deposit)
**Prepared:** 2026-11-24

---

## Project Information

| Field | Value |
|---|---|
| Project name | KoreNet |
| Token name | KoreStable V2 |
| Symbol | KUSDv2 |
| Category | Stablecoin / Settlement token |
| Description | KUSDv2 is the M1 settlement stablecoin of the KoreNet sovereign payment and settlement network — a 6-layer payment processing and settlement system with escrow smart-contract integration, issued under South African Reserve Bank license SARB/PA/BL/2026/043394F77434. KUSDv2 is issued against M0 sovereign reserves through the KoreNet MonetaryLayerV2 contract; genesis monetary structure fixes M0 at 27Q base units and M1 issuance at 5Q, of which 2Q is timelocked under an on-chain KoreTimelock controller. The token is a 6-decimal ERC-20 with AccessControl-gated issuance and a burn-to-M0 retirement cycle, deployed on Ethereum mainnet and mirrored on KoreChain (chainId 7777). |
| One-liner | Sovereign-reserve-backed M1 settlement stablecoin for the KoreNet payment network. |

## Contract Addresses

| Chain | Chain ID | Address |
|---|---|---|
| Ethereum | 1 | `0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1` |
| KoreChain | 7777 | `0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9` |

Both contracts verified: Etherscan (42/42 estate) + Sourcify match + KoreChain Blockscout (`explorer.korenet.cloud`).

## Links

- Website: https://korenet.cloud
- Whitepaper: https://whitepapers.korenet.cloud/Module_Whitepapers/15_Monetary_Layer_Final_Whitepaper.pdf
- Whitepapers index: https://whitepapers.korenet.cloud/
- Block explorer (Eth): https://etherscan.io/token/0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1
- Block explorer (KoreChain): https://explorer.korenet.cloud
- GitHub: https://github.com/Kore-Collective-Pty-Ltd/KoreNet
- License: SARB/PA/BL/2026/043394F77434

## Logo

- 256px: https://whitepapers.korenet.cloud/brand/korenation-royal-crest-256.png ✅ live
- 512px: https://whitepapers.korenet.cloud/brand/korenation-royal-crest-512.png ✅ live
- 128px: https://whitepapers.korenet.cloud/brand/korenation-royal-crest-128.png ✅ live
- 64px: https://whitepapers.korenet.cloud/brand/korenation-royal-crest-64.png ✅ live

(CoinGecko spec: 200x200 or 250x250 PNG — use the 256px asset; verified HTTP 200 on 2026-11-24)

## Market Data (post-mint)

- DEX: Uniswap V3, KUSDv2/USDT 0.05% fee
- Pool: `0x4219457EF303F8d8ed3072E5BDDd7263FF5379B9`
- Position: two-sided mint ticks [-100, 0], ~100M USDT + ~100.5M KUSDv2 (~$200M TVL) — pending multisig txIds 13–15
- Pre-existing: one-sided 50M KUSDv2 sell offer NFT #1387303 at ticks [0,480]

## Missing Before Submission

- [ ] **Official socials** — Twitter/X, Telegram, Discord, or contact email (CoinGecko requires at least one community channel)
- [ ] **CoinGecko account** — project must register at coingecko.com first
- [ ] **Active market confirmation** — wait for mint execution + first trades so CoinGecko's indexer sees live pool data

## Etherscan Token Update (parallel track)

- Path: Etherscan account → Token Update request (contract already verified)
- Package: `kusdv2-listing-package-20261021.json` (updated 2026-11-24)
- Blocker: Etherscan account login + submission (human step)

## CoinMarketCap (parallel track)

- Form: https://coinmarketcap.com/request/
- Same assets; also needs CMC account + socials
