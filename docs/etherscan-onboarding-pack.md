# Etherscan Onboarding Pack

This document contains everything needed to list KoreNet (KBTC) on Etherscan
as a verified token.

## Token Information

| Field | Value |
|---|---|
| Token Name | KoreNet BTC (KBTC) |
| Token Symbol | KBTC |
| Decimals | 8 |
| Total Supply | Dynamic (proof-of-reserves) |
| Contract Address | `0x…` (mainnet, see legitimacy-etherscan.md) |
| Token Type | ERC-20 |
| Chain | Ethereum Mainnet (chainId 1) |

## Required Assets

- [ ] Token logo (PNG, 32×32 and 128×128 px, transparent background)
- [ ] Project website URL
- [ ] GitHub repo URL (public, with source-verified contract)
- [ ] Whitepaper / technical documentation URL
- [ ] Twitter / X handle
- [ ] Contact email (legal/compliance)

## Etherscan Token Update Request

Submit via: https://etherscan.io/contactus#TokenInformation

Fields to fill:
- Contract Address: `0x…`
- Token Name: KoreNet BTC
- Website: https://korenet.cloud
- Email: compliance@korenet.cloud
- GitHub: https://github.com/KoreNet/contracts
- Logo: attach PNG 32×32

## Contract Verification Steps

1. Compile with exact Solidity version used in deployment
2. Export Standard JSON input from Hardhat:
   ```
   npx hardhat export-artifacts
   ```
3. On Etherscan → Contract → Verify & Publish
4. Select **Solidity (Standard JSON Input)**
5. Upload the exported JSON
6. Confirm compiler version + optimisation settings match

## Proof-of-Reserves Integration

Etherscan supports custom proof-of-reserves badges via the
`/api?module=stats&action=tokensupply` endpoint.  The `Explorer.ApiGateway`
service will expose this by proxying `Liquidity.Oracle /liquidity/snapshot`
and returning the total KBTC in circulation.
