# Runbook — NOWPayments Invoice Payment: USDT/USDC Acquisition Tranche 1

**Date:** 2026-11-17
**Status:** READY — awaiting payer action
**Gate class:** Financial / money movement — OWNER CONFIRMATION REQUIRED at Step 3
**Provenance:** LOCAL_IMPLEMENTATION (this runbook); invoice object is AUTHORITATIVE on NOWPayments

---

## 1. Instrument

| Field | Value |
|---|---|
| Provider | NOWPayments |
| Invoice ID | `4719142923` |
| Order ID | `KORENET-USDT-ACQ-2026-11-17-001` |
| Amount | 100,000 USD |
| Price currency | USD (fiat-priced; payer sees fiat total) |
| Pay currency | Payer-selected at checkout (fiat card/bank or crypto) |
| Invoice URL | https://nowpayments.io/payment/?iid=4719142923 |
| Created | 2026-11-17T13:56:28.912Z |
| Fixed rate | No (`is_fixed_rate=false`) — settlement amount floats with market at pay time |
| Fee mode | Fee NOT paid by user (`is_fee_paid_by_user=false`) — KoreNet account absorbs fees |

**Purpose:** Treasury stablecoin acquisition tranche 1 — funds the wKUSDv2 redemption pool.

**Known treasury state (verified on-chain 2026-11-17):** all known wallets hold **zero** USDT/USDC/ETH. This invoice is the first external-asset acquisition. Do not assume inventory exists elsewhere without Jarvis/Benjii confirmation.

---

## 2. Preconditions

- [ ] NOWPayments account is KYC/KYB verified and can accept ≥$100K fiat.
- [ ] Account custody wallet supports USDT on Ethereum mainnet for payout.
- [ ] Payer has a funding source covering ≥$100,000 USD equivalent plus any checkout fees.
- [ ] Treasury hot wallet `0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524` is monitored and its private key/custody is accessible for the withdrawal leg.

---

## 3. Payment execution (GATED — owner must confirm payer + funding source)

**Payer designation (owner instruction, 2026-11-17):** payment will be processed by **KoreNet** (treasury ops / designated agent acting on owner instruction).

**Step 3.1 — Open invoice**
Navigate to https://nowpayments.io/payment/?iid=4719142923

**Step 3.2 — Select payment method**
Choose fiat (card/bank) or crypto per KoreNet treasury's funding source. NOWPayments displays the exact amount and any network fees before confirmation.

**Step 3.3 — Confirm payment (OWNER GATE)**
Before confirming, the KoreNet operator must record:
- Which KoreNet account/wallet/custody relationship funds the payment
- Funding source (bank account, card, or crypto wallet + amount)
- This debits real funds — irreversible once broadcast/settled

Proceed only on explicit owner confirmation naming the KoreNet funding source.

**Step 3.4 — Record payment ID**
After submission, capture the NOWPayments `payment_id` from the receipt page. This is required for status tracking and reconciliation.

---

## 4. Settlement verification

- [ ] Poll payment status via NOWPayments API (`GET /v1/payment/{payment_id}`) until `payment_status = finished`.
- [ ] Confirm credited amount and currency in NOWPayments account balance.
- [ ] Screenshot/export the payment receipt → save to `KoreNet.Blockchain/evidence/monetary-v2/` as `nowpayments-receipt-{payment_id}.json`.

---

## 5. Conversion + withdrawal to treasury

NOWPayments invoices settle to account custody in the payer's crypto. To land **USDT on Ethereum**:

- [ ] In NOWPayments dashboard: convert balance to **USDT** (or create a payout/withdrawal to the desired asset).
- [ ] Withdraw USDT via **Ethereum (ERC-20)** network to:
  `0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524` (treasury hot wallet)
- [ ] **WARNING:** Do NOT select TRC-20 or BEP-20 for this leg unless intentionally stocking those chains — wrong network = lost funds.
- [ ] Record withdrawal tx hash.

---

## 6. On-chain verification (mandatory before declaring acquired)

Verify receipt on Ethereum mainnet via `https://ethereum-rpc.publicnode.com` or `https://rpc.mevblocker.io`:

```
eth_call balanceOf(0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524)
on USDT  0xdAC17F958D2ee523a2206206994597C13D831ec7 (6 decimals)
expect: ≥ 100,000e6 minus fees
```

- [ ] Record: block number, tx hash, confirmed USDT balance → append to supply-ledger evidence.
- [ ] Only after on-chain confirmation is the tranche "acquired."

---

## 7. Downstream use (separate gates)

Acquired USDT joins the redemption pool for the wKUSDv2 conversion. The full split requires further tranches:

| Tranche | Asset | Network | Target |
|---|---|---|---|
| 1 (this) | ~$100K test | USDT | Ethereum ERC-20 |
| 2 | 5,000,000,000 | USDT | Ethereum ERC-20 |
| 3 | 3,000,000,000 | USDC | Ethereum ERC-20 |
| 4 | 1,000,000,000 | USDT | Tron TRC-20 |
| 5 | 1,000,000,000 | USDT | BNB Smart Chain BEP-20 |

Tranches 2–5 cannot be paid via self-serve NOWPayments invoices at this scale — they require custodial/OTC arrangement. Escalate to Jarvis/treasury for the funding plan.

Each tranche requires its own owner gate before payment.

---

## 8. Abort / dispute

- Invoice unpaid → it expires harmlessly; no funds move.
- Paid but wrong amount/currency → NOWPayments support ticket with `payment_id`; do NOT attempt manual chain fixes.
- Funds landed on wrong network → recovery is provider-dependent; escalate immediately, record everything.

---

## 9. Evidence checklist

- [ ] Invoice creation record (this file + NOWPayments invoice `4719142923`)
- [ ] Payment receipt JSON saved to evidence dir
- [ ] Withdrawal tx hash recorded
- [ ] On-chain `balanceOf` verification at hot wallet
- [ ] Supply-ledger entry appended
- [ ] Gap-analysis artifact updated

---

*Runbook generated 2026-11-17. Payment execution is owner-gated; this document authorizes nothing by itself.*
