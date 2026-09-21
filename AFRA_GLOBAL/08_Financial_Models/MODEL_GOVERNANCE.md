# Financial Model Governance and Common Contract

| Field | Value |
|---|---|
| Title | Financial Model Governance and Common Contract |
| Document ID | AFRA-08-MODEL-GOVERNANCE |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; model runs blocked |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; independent validation pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 6.1, 7 and 8 |

## PURPOSE

Define a reproducible input, arithmetic, hierarchy and assurance contract for every financial model. This document inherits the Charter and does not establish a running engine, accounting ledger or execution authority.

## SCOPE

All models in this directory consume this versioned contract. `INTERNAL`: INV-01 is UNSET in the Charter. No populated financial model may run until an approved IPS sets it and other controlling inputs pass. Symbolic design review is possible now; no outputs, returns or balances are supplied. All MD-prefixed fields, methods and conventions below are `ASSUMPTION - PROPOSED DESIGN`, pending adoption. New Charter assumptions require Owner amendment before numerical use.

## DEPENDENCIES

| Source authority | Requirement |
|---|---|
| FUND-01..05 | Agreements and bank receipts separately classified; pledges are not cash |
| INV-01..06 | Approved return, allocation, liquidity, fee, spending and smoothing policies |
| INFL-01..03; POP-01..05 | Licensed country-specific series and explicit eligible-population derivation |
| CUR-01..06; ACC-01..07 | Local plus USD, exact arithmetic, corpus/yield and restriction segregation |
| RISK-01..08; SUS-01..06 | Adopted limits and full-horizon commitment evidence |
| Independent reviewer | Rebuild from source records, not headline model output |

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): inherited rules and Appendix B.
- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): boundaries and acceptance.
- [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md): sole owner of the corpus/yield waterfall equations.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Finance Director | Specification and source ownership | PENDING |
| Audit Branch | Independent rebuild and reconciliation | PENDING |
| Programme Owner | Adopt design and new assumptions through Charter process | PENDING |
| Legal/accounting reviewer | Confirm restrictions and accounting basis | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Common model contract and independent review forms | Draft |

## CROSS REFERENCES

[DECISION_LOG.md](../00_Programme_Governance/DECISION_LOG.md) records adoption evidence. [AMENDMENT_PROCEDURE.md](../00_Programme_Governance/AMENDMENT_PROCEDURE.md) handles new assumptions. These documents supply no financial authority.

## APPENDICES

### A. Input and Run Schema

Every input requires `parameter_id, definition_version, node_id, legal_owner, restriction_id, period_start, period_end, effective_at, value, unit, currency, price_basis, source_ref, source_record, publisher, series, vintage, licence_ref, evidence_class, confidence, limitation, prepared_by, reviewed_by, approved_ref, review_due`. Record stock/flow and cash/accrual distinctions. A field genuinely not applicable requires a reason. Money/rates are decimal strings; counts are integers; dates ISO 8601; country/subdivision IDs ISO 3166. Null is allowed only with UNSET and a missing-input reason, never coerced to zero.

Unique input key: parameter, node, legal owner, restriction, period, scenario and vintage. Retain corrections with explicit supersession. Conflicting records are DISPUTED. `VERIFIED` requires independent evidence; an adopted forecast remains ASSUMPTION. No verified input entries supplied here.

Run record: run ID, purpose, model/version, Charter/version, input snapshot hash, hierarchy/version, scenario/version, periods, precision policy, blocking IDs, output classification and independent reviewer disposition. A missing approval or input yields `BLOCKED_INPUT` with sourcing owner; expired source values are not carried forward. INV-01 gates even downstream budget-model runs. Structural symbolic tests are not financial forecasts.

### B. Variable Dictionary and Exact Formulas

| Symbol / parameter | Meaning and unit | Required source |
|---|---|---|
| t,H / MD-PERIOD, INFL-02 | Period and horizon | Adopted calendar and day-count |
| I(c,t) / INFL-01 | Positive country price index | Series, publisher and vintage |
| f(c,t) / CUR-03 | Positive USD per local currency unit | FX type and timestamp |
| e(p,t) / POP-05, MD-ELIGIBILITY | Dated individual eligibility boolean | Rules and CE/PE evidence |
| b(p,t) / MD-BENEFIT | Benefit per person/period in local currency | Adopted funded-cohort schedule |
| q(k,t),u(k,t) / MD-DEMAND, MD-UNIT-COST | Service quantity and cost per unit | Licensed demand and sourced costs |
| O(n,t) / MD-OWN-COST | Node-owned direct operating need | Unique budget/expense records |
| A(n,t),w(n,i,t) / MD-ALLOCATION, MD-WEIGHT | Yield envelope and child shares | Approved restriction-compatible allocations |
| L(n,t) / MD-LIQUIDITY | Unencumbered yield-origin liquidity | Cash and reservation evidence |
| M,kappa / MD-RESERVE-MONTHS, MD-COST-CAP | Reserve horizon and operating ratio cap | SUS-02/03 resolutions; UNSET |
| precision / MD-PRECISION | Decimal scale, rounding mode and residual rule | Adopted arithmetic policy; UNSET |

Exact finite-decimal addition and multiplication are required. Non-terminating division requires adopted precision and a disclosed residual; no binary floating point. Algebraic zero and one are constants, not empirical inputs. Null propagates even through min/max.

`pi(c,t)=I(c,t)/I(c,t-1)-1`; `Vreal(c,t)=Vnominal(c,t)*I(c,base)/I(c,t)`. Require matching series and disclose rebasing. Never deflate a global USD total with one country index.

Approved period nominal net growth factor is `(1+r_real(c,t))*(1+pi(c,t))`. INV-01 is net of fees and inflation; do not deduct INV-04 twice. Annual-to-period conversion needs approved compounding and precision; annual rate divided by period count is not an assumed conversion. Total return alone cannot supply realised cash yield. The endowment specification owns its separate cash/valuation waterfall and capital floor.

`N(n,t)=count_distinct(p where e(p,t) and benefit_owner(p,t)=n)`.

`NeedOwn(n,t)=sum_p b(p,t)+sum_k q(k,t)*u(k,t)+O(n,t)` over uniquely owned local rows. Services and cash benefits are separate measures, not additional people. `Gap(n,t)=max(0,NeedOwn(n,t)-Ausable(n,t))`. Keep source need and unpaid obligations visible; a gap does not erase liability.

`A(i,t)=w(n,i,t)*A(n,t)`; `Retained(n,t)=A(n,t)-sum_i A(i,t)`. Weights are nonnegative, sum at most one and remain UNSET without approval. Parent direct cost consumes retained capacity or an explicit child allocation, never both. Never automatically redistribute a blocked child's allocation.

### C. Hierarchy and Elimination

Proposed reporting tree: global -> region -> country -> province -> city -> district -> community. This taxonomy is not a statement of administrative law. A lawful absent level uses an explicitly typed bypass edge, not an invented government unit. Each node has one dated parent and no cycles. Every country has one primary regional owner; the Middle East/Asia/Africa overlap requires an adopted exclusive mapping. Secondary analytical tags are non-additive.

Atomic record fields: event ID, source-record ID, fund, restriction, currency, period, legal owner, reporting owner, flow/stock type, internal/external flag and paired transfer ID. Each economic event posts once. Parent subtotals are VIEW_ONLY. Consolidate either unique atomic external rows or independently reconciled child totals, never both. Endowment assets remain at their legal owner; a notional geographic share is not a new asset.

Internal transfer pairs eliminate only within the declared consolidation perimeter and in matching currency. Timing differences remain in-transit items; external counterparties are not eliminated. Shared invoice allocations carry one source invoice and allocation lineage; exclude the original from additive totals when using its allocations. Parent budgets, child spending and receipts are different stages and never summed as expenditure.

Translate each local atomic row once using f. Closing stocks use closing rates, flows their approved flow basis; show translation residuals and historical original rates. Do not add translated child totals again. Participant pseudonymous IDs have one benefit-paying owner per period, with effective-dated migration. Unlawful cross-border identity matching is not permitted merely to improve counts; unresolved deduplication blocks a unique-person total.

### D. Reconciliation, Stress and Acceptance

Stock bridge: opening + external inflows - external outflows + valuation + translation = closing. Reconcile separately by legal owner, currency and restriction; internal reallocations cancel. Compare budget, accrual cost, cash settlement and unpaid obligations separately. Bank evidence supports receipts, custody statements support positions; neither is replaced by a signed model output.

Horizon feasibility requires each due commitment to match unique, lawful, liquid yield-origin reservations available before its due date. Aggregate future income is insufficient evidence of current funding. Forecast-only capacity cannot certify UBI-08. Known shortfall pauses intake; unknown source or control blocks reliance. No corpus, borrowing or new contributions fund distributions.

Sensitivity: vary one approved path; `Delta=result_alternative-result_reference`. Relative delta divides by absolute reference only if nonzero; otherwise undefined. Joint stress records shock magnitudes, order, duration and recovery assumptions. Reverse stress searches an approved bounded grid for first infeasibility and reports its bracket, not precision beyond the grid. No scenario sizes, probabilities or results are invented.

Adversarial checks: duplicate source rejects; null return blocks; missing smoothing history blocks; parent/child dual posting rejects; net fee double-deduction rejects; restricted yield crossing purpose rejects; unrealised gains alone cannot finance cash benefits; unmatched transfer blocks; stale eligibility blocks. Independent reconstruction uses original rows and separately written calculations.

### E. Review Forms

Change form: model/version, affected equations, parameter definitions, source changes, old/new treatment, hierarchy impact, reason, independent test, dissent, approval reference and withdrawal plan.

Run sign-off form: source snapshot, classification, gate results, decimal precision, bank/custody bridges, allocation/elimination bridge, future reservations, base/downside/reverse-stress findings, unresolved differences, preparer/reviewer identities and adoption/publication references. No verified run entries supplied. Retain blocked runs and reasons; approval of this design does not approve outputs or financial actions.
