# Funder Reporting Calendar and Close Procedure

| Field | Value |
|---|---|
| Title | Funder Reporting Calendar and Close Procedure |
| Document ID | AFRA-25-REPORTING-CALENDAR |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - scheduling design pending adoption |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 4.8 |

## PURPOSE

Translate the Charter's reporting cadence into a complete close, review and coordinated-release workflow without inventing reporting dates or asserting that reports have been delivered. This document inherits the Charter.

## SCOPE

Monthly operational, quarterly financial and annual audited reporting as INTERNAL Charter requirements. Specific fiscal year, period cutoffs, close offsets, audit timetable and recipient obligations are UNSET. Administrative scheduling conventions are `ASSUMPTION - PROPOSED DESIGN`, pending adoption.

## DEPENDENCIES

Require adopted reporting periods, applicable contractual/regulatory deadlines, source-owner appointments, financial close evidence, audit engagement where relevant and an entitled-recipient list. [IR_POLICY.md](IR_POLICY.md) governs fairness and communication. No annual report is described as audited without an actual auditor's report.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): REP-01..07, ACC-03/07 and CAP-07 monthly custody reconciliation. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): timing and adverse-result disclosure.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Calendar, close and resource ownership | PENDING |
| Audit Branch | Independent assurance sequence | PENDING |
| Legal reviewer | Instrument and reporting obligations | PENDING |
| Programme Owner | Adopt calendar | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Relative calendar and close exception procedure | Draft |

## CROSS REFERENCES

[IR_POLICY.md](IR_POLICY.md) controls audience consistency; [MODEL_GOVERNANCE.md](../08_Financial_Models/MODEL_GOVERNANCE.md) defines projection/actual distinctions and reconciliation evidence.

## APPENDICES

### A. Reporting Cycle Matrix

| Cycle | Required package | Source and assurance |
|---|---|---|
| Monthly operational | Activities, service measures, source completeness, incidents, eligibility changes, open actions | Operational source owners; independent evidence review |
| Quarterly financial | Corpus/yield/restrictions, cash/accrual bridge, commitments/calls/receipts separately, costs, liquidity, adverse variance and related parties | Finance close and independent review; explicit unaudited label unless audit evidence supports otherwise |
| Annual audited | Financial statements, actual auditor report, opinion scope, basis, qualifications and responses | Qualified auditor evidence and governance review; planned audit is not completed audit |
| Material event | Event facts, uncertainty, impact and next update basis | Immediate triage under adopted event procedure; does not wait for routine period end |
| Correction | Prior value, corrected value, reason, affected periods and recipients | Independent recomputation and scoped release |

### B. Relative Schedule and Dependencies

Let P be the sourced period-end timestamp, o_s the adopted source-lock offset, o_r the review offset and o_d the release offset. Proposed calculation: `SourceLock=P+o_s`, `ReviewDue=P+o_r`, `ReleaseDue=P+o_d`, with `o_s<=o_r<=o_d`. All offsets are UNSET. Specify calendar days versus business days, time zone and holiday source before calculating; do not use an invented business-day calendar.

Where a binding deadline exists, record it directly from the applicable instrument and make the adopted internal schedule meet it. A shorter statutory clock is not extended by an internal close delay. Annual audit completion must precede use of the audited label; an interim unaudited update can explain delay without pretending to satisfy an audited-report obligation.

### C. Close Checklist

1. Confirm period boundaries, reporting basis, source snapshot and recipient obligations.
2. Reconcile bank/custody evidence, corpus/yield and restrictions; compare budget, accrual and cash measures without mixing them.
3. Document missing source periods, disputes, adverse variances, related parties and open control failures.
4. Independently rebuild material calculations from source rows. Confirm each claim's classification and limitations.
5. Obtain required legal/assurance review and exact version approval. Record report preparation date separately from period end and approval.
6. Publish through a coordinated release; retain dispatch and receipt evidence separately, including failed deliveries.
7. Close actions only when evidence supports completion; restatements use a successor version and prior-value bridge.

### D. Calendar Register Form

Fields: cycle ID; period start/end; basis; time zone; contractual/regulatory source; statutory deadline if applicable; adopted offsets and calendar source; source owner; reviewer; audit dependency; planned release; actual release; version/hash; entitled audience snapshot; delivery failures; delay reason; escalation; corrective next date and authority. Register state: **no verified entries supplied**.

### E. Delay and Reconciliation Controls

When a dependency slips, notify the accountable owner and record the impact on each obligation. Do not shift due dates silently or infer waiver from silence. A delay notice states what is missing, what remains reliable and the evidence-based next update; it does not promise an unsupported completion date. Reconcile expected cycles to issued packages and unresolved cycles, but do not claim no overdue reports without a complete adopted obligations inventory.