# 4one7 Vault → KoreSafe Stablecoin On-Chain Funding — Corridor Runbook (Operator Handoff)

This document is an **operator runbook handoff**. It captures the parameters,
prerequisite control gates, and signoff checklist for converting sovereign
vault USD allocations into real on-chain stablecoin balances in KoreSafe
custody.

> **This handoff was NOT executed.** No payment was initiated, no fiat moved,
> no tokens were minted or transferred, and no human gate was signed. The
> ledger allocations referenced below are internal KoreNet sovereign-ledger
> postings only — they carry no on-chain effect until this corridor executes
> end-to-end with external settlement confirmation.

---

## 0. Current ledger state (internal, KoreNetProd)

| Vault | Asset | Balance | Deposit address | On-chain state |
|---|---|---|---|---|
| `VAULT-INV-4ONE7-NPO-FOUNDATION-2T-USD` | USD | 1,984,000,000,000 | n/a (ledger) | n/a |
| `KORESAFE-WALLET-B4-20261011` | USDT | 5,000,000,000 | (legacy allocation) | empty |
| `KORESAFE-KC-USDT-TRC20-001` | USDT | 5,000,000,000 | `TCLQSgwoN9vf3W4yg5aLce9DsqsRKAEXsW` (Tron) | **0 USDT** — verified |
| `KORESAFE-KC-USDT-ERC20-001` | USDT | 5,000,000,000 | `0xcB03db4c504Ef877d431E8E94545dD55e57d530E` (Ethereum) | **0 USDT** — verified |
| `KORESAFE-KC-USDC-ERC20-001` | USDC | 5,000,000,000 | `0xcB03db4c504Ef877d431E8E94545dD55e57d530E` (Ethereum) | **0 USDC** — verified |
| `KORESAFE-KC-USAT-ERC20-001` | USAT | 1,000,000,000 | `0xcB03db4c504Ef877d431E8E94545dD55e57d530E` (Ethereum) | **0 USAT** — verified |
| `KORESTABLE-KUSD-ABN-DISSOLUTION-001` | KUSD | 5,000,000,000 | n/a (native) | KUSDv2 contract absent on chain 7777 |

Custody: `KORESAFE-KC-USDT-VAULT-001` key family in Key Vault `koreconfigsa`
(secrets `...-evm`, `...-tron`, `...-btc`), keygen evidence
`deployments/sovereign_evidence/alloc170-keygen-exec-20260926T113552Z.json`.

## 1. Confirmation phrase (operator types this at execution time)

```
CONFIRM RUNBOOK EXECUTION: RB-KORESAFE-STABLECOIN-FUNDING-001
```

Validated by the Runbook Executor with constant-time comparison.
Mismatch → `RUNBOOK_EXECUTION_REJECTED`.

## 2. Runbook ID

- `RB-KORESAFE-STABLECOIN-FUNDING-001`

## 3. Corridor design — the only honest path to on-chain balances

Public-chain stablecoins cannot be minted by KoreNet: Circle is the sole USDC
issuer, Tether the sole USDT/USAT issuer. On-chain funding therefore requires a
**fiat-out → issuer/exchange settlement → on-chain credit** corridor:

```
KoreNet sovereign vault (USD, ledger)
  → fiat payout rail (SWIFT wire / bank instruction to issuer or exchange)
  → issuer/exchange receives USD, credits tokens to bound deposit address
  → on-chain confirmation (N block confirmations)
  → KoreNet ledger entries flipped from ALLOCATED to SETTLED-ONCHAIN
```

Each leg requires its own evidence; none may be marked complete on internal
assertion alone.

### 3.1 Route options per asset

| Asset | Network | Route A (issuer direct) | Route B (exchange) |
|---|---|---|---|
| USDT | Tron (TRC-20) | Tether.to redemption desk (institutional, min. threshold applies) | Exchange OTC (e.g. Kraken Institutional / Binance) → withdraw TRC-20 to `TCLQS…` |
| USDT | Ethereum (ERC-20) | Tether.to | Exchange → withdraw ERC-20 to `0xcB03…` |
| USDC | Ethereum (ERC-20) | Circle Mint account | Exchange → withdraw USDC to `0xcB03…` |
| USAT | Ethereum (ERC-20) | Tether USAT desk (US-regulated; entity eligibility required — NPO domicile check mandatory) | Limited availability — verify venue support first |
| KUSD | KoreChain 7777 | Internal mint — requires KUSDv2 contract deployment (currently absent) | n/a |

**Note on USAT:** US-regulated instrument — confirm the receiving entity
(Kore Collective Pty Ltd / Commonwealth Sovereign Reserve Bank) is eligible to
hold it before initiating the fiat leg.

## 4. Prerequisite control gates (ALL must hold — executor fails closed)

*(Items 1–7 are `mandatory: AGENTS.md gated action — money movement /
settlement requires live-fire arming plus recorded human signoffs; the
signature IS the gate; roles: sovereign signer / CEO+CFO / Ops / bank channel /
Treasury_Signer + Legal_Signer as marked; resume automation: never.)*

1. **PNR preflight / GO-LIVE armed**, kill switch disarmed.
2. **CEO + CFO quorum signoff** per leg (amount-band: billions).
3. **Ops PROCESS_ACK.**
4. **Bank-channel ACK** for the fiat payout instruction.
5. **KoreChain escrow** armed with LICK/JWT write auth; immutable envelope hash
   anchored per leg.
6. **Dual-human release control** (Treasury_Signer + Legal_Signer).
7. **Independent source-of-funds verification** — the 2T POF
   (`POF-CERT-INV-4ONE7-NPO-FOUNDATION-001-20260406`) is a KoreNet-generated
   document with unsigned signatory lines; obtain bank-channel confirmation
   from Investec before treating the vault as spendable fiat.
   *(mandatory: counterparty-direct confirmation — a self-issued POF is not
   evidence; role: treasury operator; resume automation: only on a verified
   bank feed.)*

## 5. Blocking gaps that must be closed before this runbook can execute

These are the real reasons the on-chain leg cannot run today — no gate override
fixes them:

- [ ] **No funded fiat account for the payout leg.** The 2T vault is a ledger
      assert; an actual wire requires a bank account holding real USD.
- [ ] **No issuer/exchange relationship.** No Circle Mint, Tether desk, or
      exchange OTC account is configured — add venue credentials + settlement
      account to Key Vault (`KORESAFE-FUNDING-*` secret family).
- [ ] **No broadcast/signing adapter.** Estate has LICK + Ed25519 signing
      (`sovereign-signing-mcp`) but no EVM/Tron transaction signer or RPC
      relay. Required: a signing service (Key Vault non-exportable keys →
      signed raw tx → broadcast), or custody-provider API (Fireblocks-class).
      If the funding route is issuer/exchange withdrawal to the deposit
      address, only the fiat leg is needed — no local signing required.
- [ ] **On-chain confirmation monitor.** `chain-index-agent`/`blockchainmonitor`
      must watch the deposit addresses and emit `ONCHAIN_CREDIT_CONFIRMED`
      evidence events (txid, block, confirmations).
- [ ] **USAT eligibility check** (see 3.1).
- [ ] **Gas funding.** Any KoreNet-initiated on-chain move later requires
      TRX/ETH at the addresses — currently zero.

## 6. Per-leg execution shape (operator reference — illustrative, NOT run)

For each allocation (USDT-TRC20 5B, USDT-ERC20 5B, USDC 5B, USAT 1B):

```text
runbooks_execute({
  runbookId: "RB-KORESAFE-STABLECOIN-FUNDING-001",
  parameters: {
    sourceVaultId: "VAULT-INV-4ONE7-NPO-FOUNDATION-2T-USD",
    asset: "<USDT|USDC|USAT>",
    network: "<tron-mainnet|ethereum-mainnet>",
    depositAddress: "<bound address>",
    amount: "<leg amount>",
    fiatRoute: "<issuer-desk | exchange-otc>",
    correlationId: "<uuid>"
  },
  confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-KORESAFE-STABLECOIN-FUNDING-001",
  severity: "CRITICAL"
})
```

## 7. Expected evidence per leg

- `RUNBOOK_EXECUTION_AUTHORIZED` / `COMPLETED` audit events (Service Bus).
- Fiat leg: SWIFT MT103 / bank payment confirmation + UETR.
- Settlement leg: issuer/exchange credit confirmation.
- On-chain leg: txid + block height + confirmation count from an independent
  explorer (trongrid/etherscan), cross-checked by chain-index-agent.
- Ledger flip: entry `PromotionState` ALLOCATED → SETTLED-ONCHAIN with the txid
  in `Metadata`; corrective REVERSAL if any leg fails.

## 8. Rollback / escalation

- Fiat leg fails or bounces: no ledger change; raise incident; funds remain in
  source vault.
- Fiat sent, tokens not credited within venue SLA: escalate to venue ops with
  wire reference; mark leg `SETTLEMENT_PENDING`; do NOT mark spendable.
- Wrong-address credit: irreversible — pre-flight requires a small test
  transfer (e.g. 10 units) and on-chain verification before the full amount.
- Any leg may be halted by the owner kill switch at any point.

## 9. Constraint note

This handoff records intent and the required corridor. It does not execute,
does not move funds, and does not assert that on-chain balances exist. Every
declared value above is a KoreNet ledger allocation; `declaredValueIsNotEvidence`
applies until independent on-chain confirmation is produced.
