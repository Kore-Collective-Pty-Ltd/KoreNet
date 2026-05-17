# Blockchain Asset Checklist

This is the compact deployment-oriented checklist view of the blockchain asset
surface.

## Production-Registered Tokens

| Asset | Symbol | Contract | Registered Purpose |
| --- | --- | --- | --- |
| KoreStable USD | KUSD | KoreStable | USD-pegged stablecoin |
| KoreGold Token | KGOLD | GoldBackedToken | LBMA-certified gold reserves token |
| KoreNet Master Wallet | KORE-MW | MasterWallet | Wallet metadata and capacity NFT |
| KoreGateway Bill of Lading | KBOL | BillOfLading | Tokenized shipping and trade document NFT |
| PaymentMirror Token | PMIR | PaymentMirrorToken | On-chain mirror of off-chain payment tranches |

## Production-Registered Contracts

| Contract | Purpose |
| --- | --- |
| KoreStable | Legacy stablecoin |
| SplitForwarder | Treasury, operations, and reserve split logic |
| MasterWallet | Wallet NFT system |
| KoreVault | Quantum-resistant vault security |
| KoreNow | Performance optimization layer |
| KoreNetIntegrated | Unified KoreVault and KoreNow interface |
| CentralBankEscrowSystem | Bank of Ghana escrow operations |
| KoreNetProofOfFundsRegistry | AML and risk grading registry |
| RegulatoryRegistrationSystem | Regulatory licensing and compliance |
| ABSANostroConnector | ABSA Ghana STP connector |
| LedgerSynchronizationSystem | Core banking ledger synchronization |
| GoldBackedToken | Gold-backed ERC-20 |
| BillOfLading | Tokenized trade finance NFT |
| KoreEscrow | ITT settlement escrow |
| KoreChainNotary | Document anchoring |
| OmniversalEscrow | 109-mainnet, fiat, and CBDC escrow |
| PaymentMirrorToken | Off-chain tranche mirror token |
| PrivateKoreLiquidityFactory | Factory for curated private KoreStable pairs |
| PrivateKoreLiquidityPair | Whitelist-gated private AMM pair |

## Production Pairing And Peg Checklist

- KUSD: explicitly registered as USD-pegged
- KGOLD: explicitly registered as gold-backed
- PMIR: mirrors off-chain payment tranches, not a free-floating asset
- KoreDEX registered pairs:
  - M0/KoreStable
  - M1/KoreStable
  - USDC/KoreStable
  - USDT/KoreStable
  - TRC20/KoreStable
  - BTC/KoreStable
  - KoreBTC/KoreStable

## Current Code-Preferred Symbols

| Asset | Current Preferred Symbol |
| --- | --- |
| KoreStable | KUSDv2 |
| Kore Coin | KORECOIN |
| KoreGold | KGOLD |
| KoreSilver | KAG |
| Kore Sovereign | KSOVv2 |
| PaymentMirror | PMIR |
| Wrapped KoreBTC | wKBTC |

## Naming Split Checklist

- Stablecoin legacy symbol: `KUSD`
- Stablecoin v2 symbol: `KUSDv2`
- Sovereign legacy symbol: `KSOV`
- Sovereign v2 symbol: `KSOVv2`

## Primary Source Files

- [KoreNet.Blockchain/deployments/contract-registry.json](../KoreNet.Blockchain/deployments/contract-registry.json)
- [KoreNet.Blockchain/contracts_v2/KoreStableV2.sol](../KoreNet.Blockchain/contracts_v2/KoreStableV2.sol)
- [KoreNet.Blockchain/contracts_v2/KoreCoin.sol](../KoreNet.Blockchain/contracts_v2/KoreCoin.sol)
- [src/core/smartContracts/GoldBackedToken.sol](../src/core/smartContracts/GoldBackedToken.sol)