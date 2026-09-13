# Proposed Use of Funds and Allocation Controls

| Field | Value |
|---|---|
| Title | Proposed Use of Funds and Allocation Controls |
| Document ID | AFRA-07-USE-OF-FUNDS |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - no financial instruction or approved allocation |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | The Jurist; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 4.1, 4.6, 6.1 and 8 |

## PURPOSE

Define how a future use schedule would distinguish funding evidence, permanent capital, distributable yield, restrictions and programme expenditure. This document inherits the Charter and creates no appropriation, payment instruction or authority to draw funds.

## SCOPE

Internal proposed allocation design. `INTERNAL`: funding is recognised only on bank-confirmed receipt under Article 4.1; corpus is permanent and benefits yield-only. `UNSET`: actual funding, use amounts and percentage allocations are not supplied. All supplemental allocation conventions are `ASSUMPTION - PROPOSED DESIGN`, pending adoption.

## DEPENDENCIES

Require independently confirmed receipts, executed fund restrictions, legal-owner evidence, approved IPS and costs, funded-horizon commitments and independent reconciliation. [MODEL_GOVERNANCE.md](../08_Financial_Models/MODEL_GOVERNANCE.md) supplies the hierarchy/decimal contract; [BENJII_GLOBAL_ENDOWMENT.md](../08_Financial_Models/BENJII_GLOBAL_ENDOWMENT.md) supplies yield capacity. New assumptions require Charter amendment before use.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): FUND, ACC-04/05, UBI-01/02, CAP, SUS and REIN. [PROSPECTUS.md](PROSPECTUS.md) and [RISK_DISCLOSURE.md](RISK_DISCLOSURE.md): balanced funding disclosure.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Finance Director | Source/use and restriction reconciliation | PENDING |
| Audit Branch | Independent receipt and yield provenance check | PENDING |
| The Jurist / Lex | Confirm permitted uses under instrument terms | PENDING |
| Programme Owner | Adopt schedule design; separately approve actual allocations | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Internal source/use schedule and controls | Draft |

## CROSS REFERENCES

[GLOBAL_MODEL.md](../08_Financial_Models/GLOBAL_MODEL.md) consolidates unique uses. [RISK_DISCLOSURE.md](RISK_DISCLOSURE.md) explains that capital preservation is not a guarantee of investment outcomes.

## APPENDICES

### A. Source and Use Classification

| Source or use | Required treatment |
|---|---|
| Pledge, indicative offer or commitment | Separate non-cash disclosure; never included in receipts |
| Bank-confirmed permanent-capital contribution | Corpus with legal-owner and restriction evidence; never benefit funding |
| Grant receipt | Separate restricted-fund record and legal-use assessment; not investment yield |
| Membership | Free under MEM-01; no assumed membership-income source despite FUND-05's register field |
| Realised net investment yield | Separately proven cash origin and costs; candidate for governed programme use |
| Unrealised gain | Valuation movement only; no cash benefit capacity |
| Real-preservation reinvestment | Yield applied first to repair real corpus floor, subject to adopted method |
| Operating costs | Yield-funded within published adopted cost-ratio cap |
| Benefit/service allocations | Yield-origin, restricted-purpose and funded-horizon tests required |
| Surplus reinvestment | Separate from unspent reserved yield; capitalised amounts become corpus |

The programme purposes include health, education, housing, food security and income support as INTERNAL Charter mission. No percentage split or delivered outcome is asserted. Grant use not clearly compatible with the Charter remains unresolved; this draft does not create a grant-funded exception to yield-only doctrine.

### B. Allocation and Reconciliation Equations

For each compatible yield pool and period, `AvailableUse=approved_usable_yield_capacity`; `ChildAllocation(i)=AvailableUse*w(i)`; `Retained=AvailableUse-sum_i ChildAllocation(i)`. Weights are adopted inputs with nonnegative values summing at most one, not defaults. Restrictions follow each yield lot to its terminal use.

Proposed-use schedule must reconcile `OpeningUnspentYield+NetCashYield=OperatingUse+BenefitUse+Reinvestment+ClosingUnspentYield`, with each reinvestment/cost defined by the endowment contract. This identity is symbolic, not a financial output. Separate capital bridge reconciles opening corpus, bank-confirmed capital contributions, valuations and reinvestment. Never net these bridges together to conceal corpus encroachment.

Parent allocation, child receipt of an internal transfer and terminal expense are distinct lifecycle stages. Consolidated expense includes only unique terminal external expense records. Shared cost allocations reconcile to one originating invoice and residual. Maintain budget, accrual expense, cash payment and remaining obligation separately.

### C. Proposed Schedule Form

Required fields: schedule/version; period; legal owner; source event and bank/custody reference; source class; currency; exact decimal amount or UNSET reason; fund/purpose restriction; yield-lot provenance; proposed use/category; hierarchy node and parent; allocation ID; unique final expense ID; due date; funded-horizon reservation; cost-cap test; unused balance; preparer; independent reviewer; approvals.

Schedule contents: **no verified entries supplied**. An empty schedule cannot certify zero resources or zero commitments. No bank account details or remittance instructions belong in this draft.

### D. Change and Shortfall Procedure

Before recommending reallocation, identify the original restriction, affected beneficiaries, contractual obligations and authority. Reperform source/use, liquidity and horizon checks; show prior and revised proposed amounts and rationale. No silent reweighting of ineligible country shares. If capacity falls short, flag intake pause and review existing obligations under UBI-02/SUS-05; do not bridge with borrowing, corpus or new contributions. Record adverse consequences with equal prominence and obtain independent review before any external schedule release.