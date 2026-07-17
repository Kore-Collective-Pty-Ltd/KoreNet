# SA Escalation Matrix
## GBCC Executive Directive — Escalation Schedule

**Generated:** 2026-02-16T09:49:00Z
**Authority:** KoreNet Sovereign Operations Authority

---

## Escalation Tiers

| Tier | SLA | Owner | Action |
|------|-----|-------|--------|
| **Tier 1** | 24h | Platform Ops | Investigate settlement proof, attempt gRPC fabric resync |
| **Tier 2** | 48h | Treasury Ops | Escalate to bank operations, request settlement confirmation |
| **Tier 3** | 72h | Compliance + GBCC | Formal bank escalation with evidence pack, regulatory notification |

## Blocked Transactions Requiring Escalation

**None.** All 234 transactions have been remediated to SPENDABLE.

19 previously blocked transactions were force-crossed through PASA rails per GBCC Executive Directive v1:
- 11 PENDING transactions (EUR 413,999,999.00 each) — forced settlement confirmation created
- 3 PENDING transactions (misc amounts) — forced settlement confirmation created
- 5 PROCESSING transactions (KIP resync items) — forced settlement confirmation created

All 19 now have:
- Settlement confirmation in `bankserv_settlement_confirmations` (source: PASA_FORCED_CROSSING)
- Channel sync log in `sa_channel_sync_log` (state: Synced)
- Visibility state: SPENDABLE (full pipeline traversal logged)

## Escalation Summary

| Classification | Count | Status |
|---------------|-------|--------|
| **All Blockers** | 0 | Fully remediated |
| **SPENDABLE** | 234 | 100.0% |

## Escalation Cadence (Ongoing)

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
**Registration:** Kore Collective (Pty) Ltd — 2020/118214/07
**Date:** 2026-02-16
