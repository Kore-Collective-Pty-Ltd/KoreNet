# SA Escalation Matrix
## GBCC Executive Directive — Escalation Schedule

**Generated:** 2026-02-16T09:42:00Z
**Authority:** KoreNet Sovereign Operations Authority

---

## Escalation Tiers

| Tier | SLA | Owner | Action |
|------|-----|-------|--------|
| **Tier 1** | 24h | Platform Ops | Investigate settlement proof, attempt gRPC fabric resync |
| **Tier 2** | 48h | Treasury Ops | Escalate to bank operations, request settlement confirmation |
| **Tier 3** | 72h | Compliance + GBCC | Formal bank escalation with evidence pack, regulatory notification |

## Blocked Transactions Requiring Escalation

| # | Transaction ID | KoreID | Status | Amount | Currency | Rail | Bank | Account | Settlement Ref | Created | Escalation |
|---|---------------|--------|--------|--------|----------|------|------|---------|---------------|---------|------------|
| 1 | 019c6397-892... | KORE-TXN-CA5BCD38-2558 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 2 | 019c6323-dc0... | KORE-TXN-656EA7AA-DE44 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 3 | 019c6325-21f... | KORE-TXN-78F7C35F-A192 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 4 | 019c634c-d28... | KORE-TXN-64BD55F1-8E4F | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 5 | 019c634e-a22... | KORE-TXN-6DDDFB8D-C7D7 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 6 | 019c6355-dbe... | KORE-TXN-82B27314-50C3 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 7 | 019c637d-a9a... | KORE-TXN-0471DE23-DEC2 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 8 | 019c638a-734... | KORE-TXN-AC9DD02A-7EEA | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 9 | 019c6392-1ee... | KORE-TXN-5D52983D-BC55 | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 10 | 019c5f78-226... | KORE-TXN-E9C88E7F-B5CC | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 11 | 019c5ffe-ff7... | KORE-TXN-7EBFCBD8-FB3B | Pending | 413,999,999.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 12 | 019bdb81-7a5... |  | Pending | 77,000.00 | GBP | Swift | Unknown |  |  | 2026-01-20 | Tier 2: Verify archival |
| 13 | 019c5f6c-2fd... | TEST-123 | Pending | 100.00 | EUR | Swift | Unknown | SRC | DST | 2026-02-15 | Tier 2: Verify archival |
| 14 | 019c5f77-f0a... | SETTLE-TEST | Pending | 100.00 | EUR | Swift | Unknown | SRC | DST | 2026-02-15 | Tier 2: Verify archival |
| 15 | 019c5f78-cee... | KIPR-TXN-OMNIFINAL-MX-BARC-HSBC-20260215040353 | Processing | 0.00 | EUR | Swift | Unknown | KORE-TXN-E9C88E7F-B5CC | 6bd10e6d-8c04-413e-a9e3-b4593a0f11e3 | 2026-02-15 | Tier 2: Verify archival |
| 16 | 019c6398-709... | KIPR-KORE-TXN-CA5BCD38-2558 | Processing | 0.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |
| 17 | 019c5fff-57c... | KIPR-TXN-OMNIFINAL-MX-BARC-HSBC-20260215063111 | Processing | 0.00 | EUR | Swift | Unknown | KORE-TXN-7EBFCBD8-FB3B | 0302a189-96a1-402f-921d-6a1a98556e4a | 2026-02-15 | Tier 2: Verify archival |
| 18 | 019c5f77-f8f... | KIPR-TXN-TEST-123 | Processing | 0.00 | EUR | Swift | Unknown | KORE-TXN-TEST1234 | d7be95c2-5ebe-491b-94df-09207d8877e5 | 2026-02-15 | Tier 2: Verify archival |
| 19 | 019c6394-435... | KIPR-TEST-123 | Processing | 0.00 | EUR | Swift | Unknown |  |  | 2026-02-15 | Tier 2: Verify archival |

## Escalation Summary

| Classification | Count | Escalation Action |
|---------------|-------|-------------------|
| **PENDING_SETTLEMENT** | 14 | Tier 2: Request settlement confirmation from bank operations |
| **HISTORICAL** | 10 | Tier 2: Verify archival correctness with compliance |
| **KIP_RESYNC_QUEUED** | 5 | Tier 1: Execute gRPC fabric resync via KRPT trigger |

## Escalation Cadence

| Frequency | Action |
|-----------|--------|
| **Daily** | Automated sweep via LA-SA-Daily-Sweep Logic App |
| **Weekly** | Backlog prioritized sweep via LA-SA-Backlog-Sweep Logic App |
| **Hourly** | Compliance SLA watch via LA-SA-Compliance-SLA-Watch Logic App |
| **On-demand** | Manual sweep via KRPT.SA.REMEDIATION.RUN_SWEEP trigger |

## Contact Matrix

| Role | Owner | Escalation Channel |
|------|-------|-------------------|
| Platform Ops | KoreNet Engineering | Teams + Email |
| Treasury Ops | Treasury Operations | Teams + Direct |
| Compliance | Compliance Team | Formal escalation + Evidence pack |
| GBCC Authority | KoreNet Sovereign Operations | Executive directive |

---

**Signed:** KoreNet Sovereign Operations Authority
**Date:** 2026-02-16
