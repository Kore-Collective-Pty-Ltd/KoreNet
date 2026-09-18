# Americas Regional Financial Model

| Field | Value |
|---|---|
| Title | Americas Regional Financial Model |
| Document ID | AFRA-08-AMERICAS-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 7 and 8 |

## PURPOSE

Specify a regional view with explicit national reporting periods, currency translation and source-cutoff controls. This document inherits the Charter and does not establish actual coverage, grants or financial performance.

## SCOPE

Only an adopted exclusive Americas country set. `INTERNAL`: INV-01 is UNSET and no run or outputs are supplied. `ASSUMPTION - PROPOSED DESIGN`: period harmonisation and grant/receipt comparisons await adoption; no country, grant, institution or investor entry is invented.

## DEPENDENCIES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) supplies schemas, decimal rules and allocation hierarchy; [GLOBAL_MODEL.md](GLOBAL_MODEL.md) controls consolidation perimeter. Require CE evidence, country-specific INFL/POP sources, CUR-03, FUND-01..05 and source transactions covering complete equivalent periods. An executed grant award is not bank-confirmed cash.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): FUND recognition rule, CUR-06, ACC-03/05 and REP-02/07. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): evidence and independent rebuild.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Cutoffs, cash/accrual and FX | PENDING |
| Audit Branch | Independent reconstruction | PENDING |
| Programme Owner | Adopt mapping and proposed parameters | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Americas regional model and period bridge | Draft |

## CROSS REFERENCES

[GLOBAL_MODEL.md](GLOBAL_MODEL.md) consumes this view. [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) supplies yield-only capacity; grant cash never becomes investment yield by consolidation.

## APPENDICES

### A. Variables and Input Extension

| Symbol / ID | Definition / unit | Validation |
|---|---|---|
| C_M / MD-AMERICAS-MAP | Primary country set | Adopted, effective-dated mapping |
| X(j),date(j) / MD-ATOMIC-FLOW, MD-PERIOD | Event amount and recognition date | Original source plus cash/accrual class |
| f(j) / CUR-03 | USD/local currency rate | Historical basis and timestamp |
| P_M,w_M / MD-ALLOCATION, MD-WEIGHT | Parent yield budget and country weights | Adopted restriction-compatible shares |
| Gaward,Gcash / FUND-04, MD-GRANT-RECEIPT | Award amount and independently received grant cash | Separate original evidence and restriction |
| lag(c) / MD-AMERICAS-REPORT-LAG | Reporting delay in periods | Approved stress input, UNSET |

Add `source_fiscal_period, programme_period, source_timezone, recognition_date, bank_value_date, completeness_cutoff, award_ref`. No verified input entries supplied. Dates are not shifted between time zones without recording both values and the conversion basis.

### B. Exact Period and Allocation Equations

For programme interval `[start,end)`, `Flow(c,t)=sum_unique_j X(j) where start<=recognition_date(j)<end`. Require transaction detail; do not prorate an annual reported total into monthly figures. Stock values are measured at a dated point, not summed across periods.

`RegionalUSD(t)=sum_c Flow(c,t)*approved_flow_FX(c,t)+OwnRegionalUSD(t)` only when the period FX basis is approved for those flows; otherwise translate atomic dated flows. `A(c,t)=P_M(t)*w_M(c,t)` and `Retained=P_M-sum_c A(c,t)`. Parent allocations are not child receipts in the external funding total.

Grant reconciliation is a separate award-to-cash bridge with reductions, conditions and receivables explicitly sourced. Neither Gaward nor Gcash enters the investment-yield pool. Do not treat the difference as overdue without a sourced contractual due date.

### C. Checks and Reconciliation

Verify half-open period boundaries exclude duplicates, country fiscal-to-programme mapping is complete, accrued expenses differ from cash payments, and corrections preserve prior values. Pair internal transfers; reconcile parent allocation and country totals independently to atomic source rows. Late reports produce INCOMPLETE, never a complete regional zero or a regional extrapolation.

### D. Sensitivity and Stress

Test approved reporting delay without changing underlying economic activity: the output should lose completeness, not manufacture a loss. Separately stress contractual cash delays, country FX paths and unit costs. Retain original due dates and show reserve exhaustion by country. Never fill a missing country's performance with an average or assume forecast receipts are available for commitments. INV-01 and all shock parameters must be approved before runs.

### E. Period-Close Review Form

Capture source fiscal periods, target periods, cutoffs, dates/time zones, source completeness, award-versus-receipt classification, FX versions, intercompany eliminations, restriction mapping, independent differences, stress IDs and sign-offs. An incomplete regional view must state precisely which countries and periods are missing before any publication review.