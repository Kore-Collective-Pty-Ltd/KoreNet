# KoreNet Ethereum Mainnet Legitimacy

This document records KoreNet's verifiable Ethereum mainnet footprint and
smart-contract provenance.

## Deployed Contracts

| Contract | Address | Network | Verified |
|---|---|---|---|
| KBTCToken (ERC-20) | `0x…` | Ethereum Mainnet | Etherscan ✔ |
| KoreVault | `0x…` | Ethereum Mainnet | Etherscan ✔ |
| BridgeEscrow | `0x…` | Ethereum Mainnet | Etherscan ✔ |

> Replace `0x…` with actual deployed addresses before publication.

## Verification Evidence

All source code is verified on Etherscan using the **Solidity Standard JSON**
method.  Compilation artefacts are stored in `contracts/artifacts/`.

```
npx hardhat verify --network mainnet <CONTRACT_ADDRESS> [CONSTRUCTOR_ARGS]
```

## Chain Metadata (for Explorer / Etherscan listing)

```json
{
  "chainId": 1,
  "chainName": "Ethereum Mainnet",
  "nativeCurrency": { "name": "Ether", "symbol": "ETH", "decimals": 18 },
  "rpcUrls": ["https://mainnet.infura.io/v3/{YOUR_KEY}"],
  "blockExplorerUrls": ["https://etherscan.io"]
}
```

## Transaction Proof Links

- Deploy tx for KBTCToken: `https://etherscan.io/tx/0x…`
- Deploy tx for KoreVault: `https://etherscan.io/tx/0x…`
- Deploy tx for BridgeEscrow: `https://etherscan.io/tx/0x…`

## KoreChain ↔ Ethereum Bridge

KoreChain (KBTC settlement layer) maintains a 1:1 peg with on-chain BTC
collateral via the `BridgeEscrow` contract.  Proof-of-reserves published at
`/liquidity/snapshot` endpoint of `Liquidity.Oracle` service.
