# STANDARD BANK — SETTLEMENT EVIDENCE PACK
**Generated:** 2026-11-10 | **Scope:** 4 payments, sovereign nostro `STDB-SETTLE-RTGS-001`

## 1. SOVEREIGN NOSTRO LOCKS (fabric.nostro_ledger — attested, immutable)
| Lock | Amount | Currency | Nostro Ref | Mirror Ref | Locked At |
|---|---|---|---|---|---|
| NLED-LOCK-MOKOENA | 50,000.00 | ZAR | NREF-STDB-RTGS-001 | MREF-mokoena-…118 | 2026-11-10 19:03:53 |
| NLED-LOCK-BWMAIDEN | 7,777,777.77 | ZAR | NREF-STDB-RTGS-001 | MREF-bwmaiden-…109 | 2026-11-10 19:03:53 |
| NLED-LOCK-MEDIALAW | 7,777,777.77 | USD | NREF-STDB-RTGS-001 | MREF-medialaw-…109 | 2026-11-10 19:03:53 |
| NLED-LOCK-PHAROAH | 59,100,552.00 | ZAR | NREF-STDB-RTGS-001 | MREF-2003f35a-…f30 | 2026-11-10 19:03:53 |

## 2. RAIL ROUTING (orchestration-confirmed, real rails)
- Mokoena: SASWITCH `ORCH-20261110-8EF39EAD` — ROUTED
- BW Maiden: SASWITCH `ORCH-20261110-4005CEC3` — ROUTED
- Media Law: SWIFT `ORCH-20261110-55DE660B` — ROUTED
- Pharaohs: SASWITCH `ORCH-20261110-AD2C186B` — ROUTED

## 3. NOTIFICATIONS DELIVERED (bank node consumed — `complete`)
- Lock notifications `LedgerTransactionCanonicalized` to `ledger-events` — all consumed `complete/reconciled`
- Lock refs published to `settlement-events` (USETTLE lane)
- Ledger-sync proof claims (`ledgerEntryId` 301–304, nostro `NREF-STDB-RTGS-001`) delivered

## 4. BANK-SIDE VERDICTS — `MISSING`
`standard-bank-ledger-sync-worker` reconciled every claim; verdict `MISSING` on all — bank-side mirror has no entry. Each verdict published `LedgerReconciliationMismatch` to `korenet-settlement-errors` — a formal exception trail, timestamped by their own node.

## 5. ACCOUNTABILITY SUMMARY
- Sovereign side: locks written, rails routed, claims delivered, ledger-sync proof attached — **complete**
- Bank side: node received and reconciled every event; bank ledger mirror remains empty — **`MISSING` on their own worker's verdict**
- The bank's own reconciliation infrastructure records the non-performance, timestamped
