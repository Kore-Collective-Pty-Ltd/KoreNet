# KoreNet Master Wallet Liquidity Report

Generated: 2026-10-10T18:18:03.271Z
Wallets: 4 | Networks: korechain (7777), ethereum (1)

| Wallet | Symbol | Chain | Designation | Supply | Max Capacity | Available | Utilisation | Public Mint | Paused |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet Master Wallet - Tokenised Funds | KORE-TF1 | korechain (7777) | TOKENISED_FUNDS | 1 | 5 000 000 000 | 4 999 999 999 | 0.0000% | true | false |
| KoreNet Master Wallet - M1 Ethereum | KORE-M1E | korechain (7777) | M1_ETHEREUM_TOKENS | 1 | 5 000 000 000 | 4 999 999 999 | 0.0000% | true | false |
| KoreNet Master Wallet - Tokenised Funds | KORE-TF1 | ethereum (1) | TOKENISED_FUNDS | 1 | 5 000 000 000 | 4 999 999 999 | 0.0000% | true | false |
| KoreNet Master Wallet - M1 Ethereum | KORE-M1E | ethereum (1) | M1_ETHEREUM_TOKENS | 1 | 5 000 000 000 | 4 999 999 999 | 0.0000% | true | false |

## Aggregate liquidity

- **tokenised_fund_units**: 2 issued / 10 000 000 000 capacity across 2 wallet(s) — 0.0000% utilised
- **m1_ethereum_tokens**: 2 issued / 10 000 000 000 capacity across 2 wallet(s) — 0.0000% utilised
- **Combined**: 4 issued / 20 000 000 000 capacity (0.0000% utilised)

## Contract addresses

- KORE-TF1 (korechain): `0x838ed514cb404E5e08F130BFDb5498a31916d770` — deploy tx `0xbdfc3e2013071a14e0e80eabbf4ebd29d10d158c756466d4a5313491e2d2f827`
- KORE-M1E (korechain): `0xDDCF75BCC161e134f1f59d0dd578bf68b67d24aF` — deploy tx `0x5b092f4b132086e6175a82c3137c9aee8037cf30b626caac61b78240b7d3072c`
- KORE-TF1 (ethereum): `0xE428530DeE9925f697a2BF59A24cAB882AbA709e` — deploy tx `0xb6168f48732586f955d077fa52d4a9bae4368e9dd776c19735a676e76256da54`
- KORE-M1E (ethereum): `0x7c32038230BD38Bcc075498b21542D30CeE9775D` — deploy tx `0x18b93fbc855c21978df754c32aae88dec3570ff53e61fccfaeb9b59d83f931df`

## Notes

- Each MasterWallet holds up to 5,000,000,000 metadata tokens (ERC-721), batch mint limit 1,000 tokens/tx.
- Token #1 on each contract is the genesis designation token recording the denomination on-chain.
- Minting fee per token: 0.001 native; fee accrual at full saturation is theoretical (4999999.9990 native per wallet).
