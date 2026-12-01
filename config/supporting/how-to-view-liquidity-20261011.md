# HOW TO VIEW LIQUIDITY — Verification Guide

KoreNet Treasury Operations · 11 October 2026

This document tells a counterparty bank, regulator, or internal operator
how to view and verify the liquidity positions referenced in the
accompanying correspondence. Bank-confirmed evidence is authoritative;
everything else is supporting.

## 1. Bank-confirmed positions (authoritative)

| Account | Bank | What proves liquidity |
|---|---|---|
| FNB-at-Investec nostro 50023258486 | Investec (IVESZAJJ) | camt.052 intraday / camt.053 / camt.054; bank statement or authenticated MT799 |
| Sender treasury TREASURY-AMERICAS-USD-001 | JPMorgan (CHASUS33XXX) | Account statement / gpi payment status |
| Deutsche custodied position | Deutsche Bank (DEUTDEFF) | Custody statement; desk confirmation per the Deutsche instructions doc |

Rule: a balance exists when the **bank confirms it** — a PDF, screenshot,
or third-party POF letter is not evidence of funds.

## 2. On-chain verification (anyone, free)

Configured vault addresses are publicly checkable on Etherscan:

- KoreSafe Kore Collective USDT deposit: `0xcB03db4c504Ef877d431E8E94545dD55e57d530E` (ERC20 USDT, contract 0xdAC1…1ec7)
- KoreSafe B4 wallet: `0x85DE8b1885eE9C2D3e8096dA9A861102A14d13A1`
- Kraken ETH deposit: `0x26411491ddec84ae663decafe922200129055480`

Status as of 11 Oct 2026: these addresses currently show **no on-chain
liquidity** — declared allocations are entitlements pending funding, not
balances. Exchange-custody balances (Kraken, Binance) live in omnibus
wallets and verify via the exchange API, not at the deposit address.

## 3. Oracle feed (canonical valuation)

- KoreOracle MCP endpoint: `mcp-koreoracle.korenet.cloud/mcp` — read-only price/market/provenance
- Valuation cadence 60s; stale feeds (>300s) fail closed
- Per-vault `oracle:` wiring in `config/vaults/*.yaml`

## 4. Facility ledger (drawn vs available)

- `RB-CHINA-LIQUIDITY-FACILITY-001` records facility entitlement,
  per-tranche draws and drawn-vs-available reporting
- Run receipts persist in `executor_persistence.runs` (Azure SQL KoreNetProd)

## 5. Payment tracking

Every outbound payment carries a UETR — searchable on the **SWIFT gpi
tracker** end-to-end. Example: Khadija EIB payment UETR
`b00e2331-7e98-5204-9198-1c6808059116`.

## 6. What to request for proof

1. camt.054/MT103 for the specific credit/debit in question
2. Authenticated bank-to-bank confirmation (MT799) via your bank's SWIFT
   channel to IVESZAJJ or CHASUS33XXX
3. On-chain transaction hash for crypto legs

Contact: KoreNet Treasury Operations — [ops contact]
