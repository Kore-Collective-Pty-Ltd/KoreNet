# Benjii Global Endowment Model Specification

| Field | Value |
|---|---|
| Title | Benjii Global Endowment Model Specification |
| Document ID | AFRA-08-BENJII-GLOBAL-ENDOWMENT |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; model run blocked |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 4, 6.1 and 8 |

## PURPOSE

Specify a segregated corpus-and-yield engine that can be independently implemented and reconciled. This document inherits the Charter and does not establish an endowment, assert assets or confer investment authority on Benjii Prime.

## SCOPE

Per-fund, per-currency capital preservation, yield availability, operating capacity, distribution capacity and reinvestment. `INTERNAL`: INV-01 is UNSET in the Charter. `UNSET`: verified opening balances, cash yields, allocations, costs and approvals have not been supplied for this model. Their existence or amount cannot be determined from this specification. All equations and timing choices are `ASSUMPTION - PROPOSED DESIGN`, pending adoption; no actual outputs or returns are presented.

## DEPENDENCIES

Inherit the full input schema, decimal contract, blocked-input semantics and hierarchy rules in [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md). Require FUND-01..05, INV-01..06, INFL-01..03, CUR-03, CAP-01..08, SUS-01..06 and REIN-01..05 evidence. Each fund's country inflation reference and currency must be approved; a global average is not a substitute.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): corpus, yield and sustainability doctrine.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): no invented return; independent rebuild.

## APPROVALS

| Role | Required decision | Status |
|---|---|---|
| Finance Director | Validate cash/valuation separation and cost assumptions | PENDING |
| Audit Branch | Rebuild waterfall and challenge restriction tagging | PENDING |
| Programme Owner | Adopt design and any new Charter assumptions | PENDING |
| Accounting/legal reviewer | Confirm fund terms, recognition and custody basis | PENDING |

## REVISION HISTORY

| Version | Date | Change | Authority |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Symbolic endowment waterfall and failure controls | Draft only |

## CROSS REFERENCES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) owns common rules. The [decision log](../00_Programme_Governance/DECISION_LOG.md) records eventual approvals. Downstream allocation consumes only approved yield capacity, not replicated corpus.

## APPENDICES

### A. Variable Dictionary and Input Records

All amounts are exact decimals in the fund's local currency; each field also carries parameter ID, source record, period, restriction, evidence class and approval under the common schema.

| Symbol / proposed ID | Definition | Required source |
|---|---|---|
| C0 / MD-CORPUS-OPEN | Opening corpus fair value, excluding yield cash | Custodian statement reconciled to fund records |
| F0 / MD-REAL-FLOOR | Opening protected capital floor in current prices | Corpus history and approved inflation basis |
| Y0 / MD-YIELD-OPEN | Unspent, unrestricted liquid yield cash, separate from corpus | Bank/custody cash and yield provenance |
| K / FUND-02, MD-CORPUS-RECEIPT | Bank-confirmed contribution legally restricted to corpus | Receipt and restriction evidence |
| U / MD-CAPITAL-MOVEMENT | Signed valuation/capital movement excluding K, yield and reinvestment | Custody bridge; negative values permitted |
| J / MD-CASH-YIELD | Net realised investment yield cash credited in period | Income/gains and fee reconciliation; not total return |
| pi / INFL-01 | Fund-specific country price change for period | Approved index observations |
| Oreq / MD-OPERATING-DUE | Operating amounts due; may not be silently reduced | Approved accrual/cash obligation schedule |
| kappa / MD-COST-CAP | Operating cap ratio of positive current net cash yield | SUS-02 resolution; proposed denominator pending adoption |
| s, W / INV-05, INV-06 | Approved period spending fraction and smoothing months | Board resolution and period conversion |
| S / MD-SMOOTHED-CORPUS | Mean of approved W prior closing corpus values | Complete same-basis history; no zero-padding |
| Breq / MD-BENEFIT-DUE | Benefit obligations due this period | Funded cohort schedule and restriction checks |
| Lfuture / MD-YIELD-RESERVE | Yield cash reserved for later due commitments | SUS-03 months and unique reservation schedule |

No verified input entries supplied. Restricted yield uses a separate instance; restrictions cannot be relaxed by aggregation. Negative J is a cash investment loss and reduces availability; if it exceeds Y0, report a cash funding deficit, not a negative distribution.

### B. Waterfall Definitions

Proposed timing: K arrives at period end, earns no current-period return and receives no current-period inflation uplift. Actual intra-period receipts require dated subperiod modelling; do not silently apply the end-period convention to them.

`Cpre = C0 + K + U`

`Fpre = F0 * (1 + pi) + K`

`Ypre = Y0 + J`

`H = max(0, Fpre - Cpre)`

`Rpres = min(max(0,Ypre), H)`

`PreservationGap = H - Rpres`

`Ocap = kappa * max(0,J)`

If Ypre is negative or PreservationGap positive, distribution capacity is zero, intake pauses and the unresolved cost/benefit obligations are disclosed in full. This is a calculated failure state once inputs are sourced, not a claim of a current failure.

When preservation passes: `Ocapacity = min(Oreq, Ocap, max(0,Ypre-Rpres))`; `OperatingGap = Oreq-Ocapacity`. For design comparison, this is capacity, not a reduction of amounts legally due. A positive OperatingGap blocks release and new intake. Do not delete the unpaid liability.

`Scap = s*S`

`Dcapacity = min(Breq, Scap, max(0,Ypre-Rpres-Ocapacity-Lfuture))`

`BenefitGap = Breq-Dcapacity`

No capacity may be released unless preservation and operating checks pass, cash is lawful and liquid, country/cohort eligibility passes and full-horizon coverage is independently evidenced. Insufficient yield means reductions or pause under UBI-02 with explicit obligation/communication review, never corpus or borrowing support.

For a feasible design period, designate approved uses `O <= Ocapacity` and `D <= Dcapacity`. Neither is an instruction. `Rgrowth = max(0,Ypre-Rpres-O-D-Lfuture)`; `Yclose = Ypre-Rpres-O-D-Rgrowth`; `Cclose = Cpre+Rpres+Rgrowth`; `Fclose = Fpre+Rgrowth`. Preservation reinvestment repairs the existing floor; growth reinvestment raises the future protected base. The floor cannot be reduced by a distribution or valuation loss.

The coexistence of liquidity retention and reinvestment requires a documented policy identifying Lfuture as reserved yield, not discretionary distributable surplus. Until that policy is adopted, retention/reinvestment allocation is blocked rather than silently chosen.

### C. Reconciliation and Unit Tests

The fund identity is `Cclose+Yclose = C0+Y0+K+U+J-O-D`. Rpres and Rgrowth are internal transfers and must cancel. Reconcile J to cash income plus realised gains less separately identified investment cash fees; reconcile U so realised gains included in J are not also included in capital appreciation. If an approved net total-return path is used, reconcile `U+J` to its investment P&L with timing adjustments and do not subtract fees twice.

Keep yield receivables and accrued expenses in an accounting bridge; a receivable is not Ypre. Translate stocks at closing FX and flows at their approved flow basis, with an explicit translation residual. Monthly custody reconciliation follows CAP-07; actual/reporting labels remain distinct from forecasts.

Independent tests: no income and no prior yield gives no distribution capacity; negative capital movement increases the preservation gap; contributions increase corpus but never yield capacity; internal reinvestment leaves combined assets unchanged; missing smoothing observations block rather than shorten W; restricted yield never funds another restriction; insufficient liquidity is not cured by illiquid unrealised gains. These are algebraic tests, not fabricated numeric examples.

### D. Sensitivity, Stress and Review Form

Sensitivity dimensions: approved real-return path, inflation path, cash-yield share, spending fraction, smoothing window, operating cost path and reserve months. Supply approved alternatives with parameter IDs; quantify changes in preservation gap, operating gap, benefit gap and first infeasible period only after the run gate passes. Joint stress: valuation loss with positive inflation and delayed cash income; test whether the reserve remains available without corpus sale for spending. Reverse stress searches the approved loss/delay grid for the first failure, preserving the grid resolution.

Review form: fund/legal owner/currency/restriction; opening statements; capital receipt evidence; price series; approved return and cash-yield decomposition; smoothing history; obligations; reserve allocation; source classifications; independent waterfall reconstruction; unresolved reconciliation items; downside findings; adoption and publication approvals. UNSET controls produce no forecast or capacity assertion.