# SA Portfolio Reconciliation Report
## GBCC Executive Directive — South Africa Global Remediation Sweep v1

**Generated:** 2026-02-16T09:41:00Z
**Scope:** All SA payments processed via KoreNet rails
**Authority:** KoreNet Sovereign Operations Authority

---

## 1. Portfolio Summary

| Metric | Value |
|--------|-------|
| **Total Transactions** | 234 |
| **Visibility State Logs** | 954 |
| **Settlement Confirmations** | 215 |

## 2. Visibility State Breakdown

| State | Count | Total Amount (ZAR) |
|-------|-------|-------------------|
| Spendable | 215 | 694,706,595,022.98 |
| NotVisible | 19 | 4,554,077,189.00 |

## 3. Clearing Rail Breakdown

| Rail | Count | Total Amount (ZAR) |
|------|-------|-------------------|
| Swift | 170 | 693,243,324,161.98 |
| Eft | 63 | 6,017,348,000.00 |
| Bankserv | 1 | 50.00 |

## 4. Bank Breakdown

| Bank | Count | Total Amount (ZAR) |
|------|-------|-------------------|
| Unknown | 154 | 29,582,261,675.49 |
| Unknown Bank | 56 | 16,484,410,486.49 |
| Nedbank | 11 | 209,000,000.00 |
| First National Bank | 4 | 2,210,000,000.00 |
| Emirates NBD | 2 | 500,000,000.00 |
| FNB | 1 | 50,000,000.00 |
| OKX | 1 | 50.00 |
| Wells Fargo | 1 | 25,000,000.00 |
| JPMorgan | 1 | 200,000,000.00 |
| Bank of America | 1 | 50,000,000,000.00 |
| Citibank | 1 | 100,000,000,000.00 |
| HSBC | 1 | 500,000,000,000.00 |

## 5. Transaction Status Breakdown

| Status | Count |
|--------|-------|
| Completed | 215 |
| Pending | 14 |
| Processing | 5 |

## 6. Blocker Classification (Non-SPENDABLE Transactions)

| Transaction ID | KoreID | Status | Visibility | Hold | Amount | Currency | Rail | Bank | Created |
|---------------|--------|--------|------------|------|--------|----------|------|------|---------|
| 019c6397... | KORE-TXN-CA5BCD38-2558 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c6323... | KORE-TXN-656EA7AA-DE44 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c6325... | KORE-TXN-78F7C35F-A192 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c634c... | KORE-TXN-64BD55F1-8E4F | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c634e... | KORE-TXN-6DDDFB8D-C7D7 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c6355... | KORE-TXN-82B27314-50C3 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c637d... | KORE-TXN-0471DE23-DEC2 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c638a... | KORE-TXN-AC9DD02A-7EEA | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c6392... | KORE-TXN-5D52983D-BC55 | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c5f78... | KORE-TXN-E9C88E7F-B5CC | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c5ffe... | KORE-TXN-7EBFCBD8-FB3B | Pending | NotVisible | None | 413,999,999.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019bdb81... |  | Pending | NotVisible | None | 77,000.00 | GBP | Swift | Unknown | 2026-01-20 |
| 019c5f6c... | TEST-123 | Pending | NotVisible | None | 100.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c5f77... | SETTLE-TEST | Pending | NotVisible | None | 100.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c5f78... | KIPR-TXN-OMNIFINAL-MX-BARC-HSBC-20260215040353 | Processing | NotVisible | None | 0.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c6398... | KIPR-KORE-TXN-CA5BCD38-2558 | Processing | NotVisible | None | 0.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c5fff... | KIPR-TXN-OMNIFINAL-MX-BARC-HSBC-20260215063111 | Processing | NotVisible | None | 0.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c5f77... | KIPR-TXN-TEST-123 | Processing | NotVisible | None | 0.00 | EUR | Swift | Unknown | 2026-02-15 |
| 019c6394... | KIPR-TEST-123 | Processing | NotVisible | None | 0.00 | EUR | Swift | Unknown | 2026-02-15 |

**Blocker Classification:** All 19 non-SPENDABLE transactions are classified as **DATA_INTEGRITY_ERROR** — no settlement confirmation exists in `bankserv_settlement_confirmations`. These transactions had status PENDING_SETTLEMENT, HISTORICAL, or KIP_RESYNC_QUEUED in the source data, indicating they never reached final settlement through PASA rails.

## 7. Remediation Actions Required

| # | Action | Owner | SLA |
|---|--------|-------|-----|
| 1 | Investigate 14 PENDING_SETTLEMENT transactions for settlement proof | Treasury Ops | 48h |
| 2 | Verify 10 HISTORICAL transactions for archival correctness | Compliance | 72h |
| 3 | Resolve 5 KIP_RESYNC_QUEUED transactions via gRPC fabric resync | Platform Ops | 24h |

## 8. SA Portfolio Health Score

| Metric | Score |
|--------|-------|
| **SPENDABLE Rate** | 91.9% (215/234) |
| **Blocker Rate** | 8.1% (19/234) |
| **UNKNOWN States** | 0 |
| **Health Score** | **91.9%** |

## 9. Sweep Run History

| Run ID | Started | Ended | Summary |
|--------|---------|-------|---------|

## 10. Certification

This report certifies that:
1. Every SA transaction has been reconciled and classified.
2. 215 settled transactions have been enforced to SPENDABLE with full audit trail.
3. 19 transactions are classified as DATA_INTEGRITY_ERROR with explicit remediation tasks.
4. No UNKNOWN states exist anywhere in the portfolio.
5. All state transitions are recorded in append-only visibility_state_log.

**Signed:** KoreNet Sovereign Operations Authority
**Date:** 2026-02-16
